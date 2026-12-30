# Architektur

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · **Deutsch**

Wie ns8-xwiki intern funktioniert. Zur Installation und täglichen Nutzung siehe die
[README](../../README.de.md).

## Netzwerk

```mermaid
flowchart LR
    B[Browser] -- "https://host/" --> T["Traefik :443<br/>Let's Encrypt optional"]
    subgraph NS8["NS8 node"]
        T -- "http://127.0.0.1:TCP_PORT" --> P
        subgraph P["rootless pod xwiki, slirp4netns"]
            X["xwiki-app<br/>Tomcat :8080"] -- "127.0.0.1:3306" --> D["mariadb-app"]
        end
        X -. "accountprovider = 10.0.2.2<br/>host loopback" .-> L["LDAP proxy<br/>of a user domain"]
        X --- VX[("volume<br/>xwiki-data")]
        D --- VD[("volume<br/>mysql-data")]
    end
    X -. "Extension Manager" .-> R["nexus.xwiki.org<br/>extensions.xwiki.org"]
```

Der Pod veröffentlicht Tomcat nur auf `127.0.0.1:TCP_PORT`. Traefik ist der einzige Weg hinein,
und `configure-module` erstellt dessen Route mit einer Umleitung von HTTP auf HTTPS.

Der Pod verwendet slirp4netns mit `allow_host_loopback=true` und bildet den Hostnamen
`accountprovider` auf `10.0.2.2` ab, den Host aus Sicht des Pods. XWiki kann den LDAP-Proxy von
NS8 einer Benutzerdomäne auf dem Host ohne jede Firewallregel erreichen. Das Modul konfiguriert
weder LDAP noch SMTP: Richten Sie diese nach der Installation in der XWiki-Administration ein.

XWiki und MariaDB teilen sich das Netzwerk des Pods, daher erreicht XWiki die Datenbank über
`127.0.0.1`.

## Komponenten

```mermaid
flowchart TB
    UI["Module UI<br/>Status, Settings, About"] -- actions --> ACT["configure-module,<br/>get-configuration"]
    ACT --> ENV["state/environment<br/>TRAEFIK_HOST, JAVA_OPTS,<br/>SUPERADMIN_PASSWORD_SET"]
    ACT --> PW["state/passwords.env<br/>DB_PASSWORD, DB_ROOT_PASSWORD,<br/>XWIKI_SUPERADMIN_PASSWORD"]
    ACT --> RT["Traefik route"]
    subgraph Start["xwiki-app.service ExecStartPre"]
        G1["bin/generate-xwiki-properties"]
        G2["bin/generate-xwiki-cfg"]
    end
    ENV & PW --> G2
    G1 --> XP["state/xwiki.properties"]
    G2 --> XC["state/xwiki.cfg"]
    XP & XC -- "mounted in WEB-INF" --> X["xwiki-app"]
    PW --> X & D["mariadb-app"]
```

`create-module` schreibt `passwords.env` mit drei zufälligen Passwörtern, Modus 0600. Es kopiert
`sql/init.sql` nach `state/initdb.d`, damit der Datenbankbenutzer `xwiki` die Schemas von
Unterwikis erstellen kann. Außerdem extrahiert es die Standarddateien `xwiki.cfg` und
`xwiki.properties` aus dem XWiki-Image in den State. Das Modul bearbeitet diese Dateien danach
an Ort und Stelle und schreibt sie nie von Grund auf neu, sodass von Hand vorgenommene
Änderungen erhalten bleiben.

Bei jedem Start von `xwiki-app` aktualisieren zwei Skripte diese Dateien:

- `generate-xwiki-properties` fügt `extension.repositories` hinzu, wenn der Eintrag fehlt, damit
  der Extension Manager das Maven-Repository von XWiki und die Registry der Erweiterungen
  erreichen kann.
- `generate-xwiki-cfg` setzt `xwiki.home` auf `https://TRAEFIK_HOST/`. Ohne diesen Wert zeigen
  die CSS- und JavaScript-Links auf das Tomcat-Backend und der Browser kann sie nicht laden. Es
  schreibt `xwiki.superadminpassword` aus `passwords.env`, für eine Java-Properties-Datei
  maskiert, und belässt `xwiki.cfg` im Modus 0600. Es fügt auch die Standard-Plugin-Liste
  hinzu, wenn `xwiki.cfg` keine enthält. Das geschieht nur, wenn `create-module` die Datei nicht
  aus dem Image extrahieren konnte: Dann hinterlässt es eine leere Datei, und nichts
  extrahiert sie später erneut.

### systemd-Units

Alle Units sind User-Units des Moduls.

| Unit | Aufgabe |
| --- | --- |
| `xwiki.service` | der rootless Pod, veröffentlicht `127.0.0.1:TCP_PORT` |
| `mariadb-app.service` | MariaDB, wartet, bis sie auf einen Ping antwortet, bevor XWiki startet |
| `xwiki-app.service` | Tomcat mit XWiki, erzeugt zuerst die Konfigurationsdateien |

## Superadmin-Passwort

```mermaid
sequenceDiagram
    actor Admin
    participant UI as Settings
    participant Mod as configure-module
    participant St as state
    participant X as xwiki-app
    Note over St: create-module: random password,<br/>SUPERADMIN_PASSWORD_SET=False
    Admin->>UI: choose a password
    UI->>Mod: superadmin_password
    Mod->>Mod: check strength, spaces, control characters
    Mod->>St: passwords.env, SUPERADMIN_PASSWORD_SET=True
    Mod->>X: restart
    X->>St: generate-xwiki-cfg writes xwiki.superadminpassword
    Mod-->>UI: get-configuration returns only superadmin_password_set
```

`superadmin` ist der in XWiki eingebaute Superuser, außerhalb der Datenbank. Das Modul gibt das
Passwort nie zurück. `get-configuration` sagt nur, ob eines gewählt wurde, und Einstellungen
zeigt statt eines leeren Feldes einen Schalter, um es zu ändern.

Eine vor dieser Einstellung erstellte Instanz hat kein `SUPERADMIN_PASSWORD_SET`. Der Hook
`update-module.d/10superadmin_password` setzt es dort auf `True`, weil diese Instanz bereits mit
einem funktionierenden zufälligen Passwort läuft. Eine neue Instanz erhält `False` von
`create-module`, daher lässt der Hook sie unverändert.

## Backup und Wiederherstellung

```mermaid
flowchart LR
    subgraph Backup
        DS["module-dump-state<br/>mariadb-dump to state/xwiki.sql"] --> RS["restic<br/>state-include.conf"] --> CS["module-cleanup-state<br/>removes xwiki.sql"]
    end
    subgraph Restore
        R1["06copyenv<br/>non secret variables"] --> R2["40restore_database<br/>xwiki.sql in a temporary MariaDB"] --> R3["50traefik<br/>configure-module"]
    end
    Backup -.-> Restore
```

Das Backup enthält `state/xwiki.sql`, `state/passwords.env`, `state/xwiki.cfg`,
`state/xwiki.properties` und das Volume `xwiki-data`
([state-include.conf](../../imageroot/etc/state-include.conf)). Das Volume `mysql-data` ist nicht
enthalten: Die Datenbank reist als Dump mit, erstellt mit `--single-transaction`, sodass XWiki
weiterläuft.

`passwords.env` kommt mit restic zurück und läuft nie über Redis. `06copyenv` stellt nur die
nicht geheimen Variablen wieder her. `40restore_database` importiert den Dump in `mysql-data`
mit einem temporären MariaDB-Container ohne Netzwerk, dann führt `50traefik`
`configure-module` mit dem gespeicherten Host und der Heap-Größe aus. Dieser Aufruf erstellt
die Route neu und startet die Dienste.

Ein Klonen oder ein Verschieben kopiert den State und die Volumes und ruft dann ebenfalls
`configure-module` auf. Es übernimmt auch `SUPERADMIN_PASSWORD_SET` von der Quelle, weil
`create-module` es in der Kopie bereits auf `False` gesetzt hat.

Sie alle übergeben `lets_encrypt: false`: Der DNS-Eintrag zeigt möglicherweise noch nicht auf
den Knoten, und ein abgelehntes Zertifikat würde die gesamte Aufgabe scheitern lassen. Eine
Kopie behält den Hostnamen ihrer Quelle, und eine nie konfigurierte Instanz bleibt so.

## Aktionen

| Aktion | Zweck |
| --- | --- |
| `create-module` | die Passwörter erzeugen, `init.sql` kopieren, `xwiki.cfg` und `xwiki.properties` aus dem Image extrahieren |
| `configure-module` | den Host und das Passwort validieren, die Traefik-Route setzen, die Einstellungen schreiben, die Dienste neu starten |
| `get-configuration` | Host, Let's Encrypt, Heap-Größe und `superadmin_password_set`, niemals ein Passwort |
| `restore-module` | die Variablen und die Datenbank wiederherstellen, dann `configure-module` ohne Let's Encrypt ausführen |
| `clone-module` | `configure-module` mit Host und Heap-Größe der Quelle ausführen, ohne Let's Encrypt |
| `destroy-module` | nur ein Platzhalter, siehe NethServer/dev#7058 |

`update-module.d` enthält zwei Hooks: `10superadmin_password`, oben beschrieben, und
`20restart`, das die bereits laufenden Dienste neu startet.
