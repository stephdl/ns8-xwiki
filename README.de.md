# ns8-xwiki

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Deutsch**

[XWiki](https://www.xwiki.org/)-Modul für [NethServer 8](https://github.com/NethServer/ns8-core).

Führt XWiki (Variante MariaDB/Tomcat) als rootless Podman-Pod neben MariaDB 11.4 aus. Der Pod
verwendet slirp4netns als Netzwerk, sodass XWiki den LDAP-Kontenanbieter von NS8 auf dem Host
ohne zusätzliche Firewallregeln erreichen kann.

## Sponsor

Die Portierung von XWiki auf NethServer 8 wurde von
[Constance Associés](https://www.constance-associes.fr/) finanziert. Unser Dank gilt Nicolas
Braun, der die Arbeit gesponsert und darum gebeten hat, sie unter der GPL-3.0-or-later zu
veröffentlichen, statt sie privat zu halten, damit jeder sie ausführen, studieren und
verbessern kann.

## Architektur

```mermaid
flowchart LR
    B[Browser] -- "https://host/" --> T["Traefik :443"] --> X
    subgraph NS8["NS8 node"]
        T
        subgraph P["rootless pod"]
            X["xwiki-app<br/>Tomcat"] --> D["mariadb-app"]
        end
        X -. "accountprovider" .-> L["LDAP proxy"]
    end
```

| Container | Image |
|-----------|-------|
| `xwiki-app` | `docker.io/xwiki`, Variante MariaDB/Tomcat |
| `mariadb-app` | `docker.io/mariadb` |

Die genauen Tags stehen in [build-images.sh](build-images.sh). In
[docs/architecture.md](docs/de/architecture.md) sind das Netzwerk, die Konfigurationsdateien, das
superadmin-Passwort und das Backup beschrieben.

## Dokumentation

- [Administratorhandbuch](docs/de/admin-guide.md): das Modul konfigurieren, erste Anmeldung,
  Anmeldung mit der Benutzerdomäne, Backup und Wiederherstellung, Migration von einer
  Bare-Metal-Installation, Fehlerbehebung.
- [Architektur](docs/de/architecture.md): Netzwerk, Konfigurationsdateien, superadmin-Passwort,
  Backup, Units und Aktionen.

## Installation

```
add-module ghcr.io/stephdl/xwiki:latest 1
```

Beispielausgabe:

```json
{"module_id":"xwiki1","image_name":"xwiki","image_url":"ghcr.io/stephdl/xwiki:latest"}
```

## Konfiguration

Die Modulinstanz heißt `xwiki1`. Starten Sie `configure-module`:

```bash
api-cli run configure-module --agent module/xwiki1 --data - <<EOF
{
  "host": "xwiki.domain.com",
  "lets_encrypt": false,
  "java_heap_mb": 1024
}
EOF
```

Parameter:

| Parameter | Typ | Beschreibung |
|-----------|------|-------------|
| `host` | string | FQDN für XWiki (z. B. `xwiki.domain.com`) |
| `lets_encrypt` | bool | Ein Let's-Encrypt-Zertifikat anfordern |
| `java_heap_mb` | int | Maximaler Heap der JVM in MB (1024–8192, Standard 1024) |
| `superadmin_password` | string | Neues Passwort des Kontos `superadmin`. Weglassen, um das aktuelle zu behalten. Mindestens 8 Zeichen mit Klein- und Großbuchstaben, einer Zahl und einem Sonderzeichen. Kein Leerzeichen am Anfang oder Ende, keine Steuerzeichen |

Der Befehl konfiguriert Traefik und startet XWiki mit den neuen Einstellungen neu.

Lesen Sie die Konfiguration wieder aus mit:

```bash
api-cli run get-configuration --agent module/xwiki1
```

Lesen Sie als Nächstes [Erste Anmeldung](docs/de/admin-guide.md#erste-anmeldung) im
Administratorhandbuch.

## Tests

Der Runner liegt in `ns8-github-actions` und wird von allen Modulen gemeinsam genutzt.
Installieren Sie ihn einmal:

    curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
    install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin

Führen Sie dann in diesem Verzeichnis aus:

    run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/xwiki:latest

Ergänzen Sie `RUN_UI_TESTS=true`, um auch die mit `ui` markierten Testfälle auszuführen. Diese
erfassen die Modulseiten von cluster-admin in `tests/outputs/browser/screenshot/`.

Die Tests liegen in `tests/xwiki.robot` (Robot Framework). Sie laufen in dieser Reihenfolge:
Installation → Konfiguration → Prüfung → Deinstallation.

Die Unit-Tests des Skripts `generate-xwiki-cfg` liegen in `tests/unit/`. Sie brauchen nur
podman:

    tests/unit/run.sh

Sie laufen mit Python 3.11 und 3.13, den Versionen des NS8-Cores, und die CI führt sie vor dem
Bauen des Images aus.

## Übersetzungen

Die Oberfläche ist in `ui/public/i18n/<lang>/translation.json` ins Englische, Französische,
Italienische, Deutsche, Spanische, Portugiesische, brasilianische Portugiesisch und Baskische
übersetzt. Diese README und die Seiten in `docs/` sind in `README.<lang>.md` und
`docs/<lang>/` ins Französische, Spanische, Italienische und Deutsche übersetzt.
