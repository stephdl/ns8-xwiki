# Administratorhandbuch

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · **Deutsch**

Dieses Handbuch ist für den NS8-Administrator, der das Modul installiert und betreibt. Wie das
Modul intern funktioniert, steht in der [Architektur](architecture.md). Zur täglichen Nutzung
des Wikis selbst siehe die
[XWiki-Dokumentation](https://www.xwiki.org/xwiki/bin/view/Documentation/).

Die Beispiele verwenden die Instanz `xwiki1`.

## Installation

```sh
add-module ghcr.io/stephdl/xwiki:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `xwiki1`.

## Seiten des Moduls

**Status** zeigt die Dienste, die Images und die Volumes der Instanz sowie den Knoten, auf dem
sie läuft. Ein angehaltener oder fehlgeschlagener Dienst erscheint dort.
**Anwendung neu starten** startet die Instanz neu. Das Wiki ist dabei für kurze Zeit nicht
verfügbar.

**Einstellungen** enthält den Hostnamen, das Let's-Encrypt-Zertifikat, das Passwort von
`superadmin` und den Arbeitsspeicher von XWiki. **Speichern** bleibt am unteren Bildschirmrand
und nennt die abgelehnten Felder.

**Über** zeigt die Version des Moduls und die Version von XWiki, die es ausführt.

## Erste Konfiguration

Legen Sie in **Einstellungen** den Hostnamen des Wikis fest, zum Beispiel `wiki.example.org`.
Sein DNS-Eintrag muss auf den Knoten zeigen. Aktivieren Sie **LE-Zertifikat anfordern**
(Let's Encrypt) nur, wenn der Name aus dem Internet auf Port 80 erreichbar ist.

Wählen Sie das Passwort von `superadmin` auf derselben Seite. Sie benötigen es für die erste
Anmeldung.

Speichern Sie. Das Modul erstellt die Route in Traefik und startet XWiki neu. Dasselbe geht auf
der Kommandozeile, siehe [Konfiguration](../../README.de.md#konfiguration) in der README.

### Arbeitsspeicher

Die **JVM-Heap-Größe (MB)** legt den Arbeitsspeicher von XWiki fest, von 1024 bis 8192 MB,
standardmäßig 1024. Erhöhen Sie den Wert, wenn XWiki langsam ist oder seine Protokolle
Speicherfehler (out-of-memory) zeigen. Lassen Sie Platz für MariaDB und die anderen Module des
Knotens.

## Erste Anmeldung

Eine neue Instanz ist leer. Beim ersten Besuch öffnet XWiki den Distribution Wizard
(Distributionsassistenten), der das Flavor XWiki Standard installiert. Melden Sie sich als
`superadmin` an, um ihn auszuführen.

`superadmin` ist der in XWiki eingebaute Superuser. Er ist nicht in der Datenbank gespeichert.
Wählen Sie sein Passwort auf der Seite Einstellungen oder mit dem Parameter
`superadmin_password` von `configure-module`. Das Modul bewahrt es in `state/passwords.env` auf
und schreibt es bei jedem Start in `xwiki.cfg`. Es wird nie wieder angezeigt: Wenn es verloren
geht, legen Sie in den Einstellungen ein neues fest.

Bis ein Passwort gewählt wird, behält `superadmin` das bei der Installation erzeugte zufällige
Passwort. Eine von Version 1.1.4 oder älter aktualisierte Instanz behält ebenfalls ihr
zufälliges Passwort, und Einstellungen bietet nur an, es zu ändern. Lesen Sie es bei Bedarf vom
Knoten aus:

```bash
runagent -m xwiki1 grep XWIKI_SUPERADMIN_PASSWORD passwords.env
```

Bis das Flavor installiert ist, haben die Mitglieder von `XWikiAdminGroup` keine Adminrechte:
Erst das Flavor vergibt sie. Wenn der Assistent abgeschlossen ist, erstellen Sie Ihr eigenes
Admin-Konto und verwenden Sie `superadmin` nur zur Wiederherstellung.

## Anmeldung mit der Benutzerdomäne

Das Modul verbindet XWiki nicht mit einer Benutzerdomäne. Tun Sie dies von Hand in der
XWiki-Administration, nachdem das Flavor installiert ist, mit der Erweiterung
[LDAP Authenticator](https://extensions.xwiki.org/xwiki/bin/view/Extension/LDAP/Authenticator/).
Von XWiki aus antwortet der LDAP-Proxy von NS8 des Knotens unter dem Hostnamen
`accountprovider`.

Halten Sie dabei das Passwort von `superadmin` bereit. Eine falsche LDAP-Einstellung kann alle
Domänenbenutzer aussperren, und `superadmin` funktioniert weiterhin, weil er nicht über LDAP
läuft.

## Backup, Wiederherstellung und Klonen

Das NS8-Backup des Moduls enthält die Datenbank, als Dump erstellt, während XWiki läuft, das
Volume `xwiki-data` mit den Anhängen und den Erweiterungen sowie die Konfigurationsdateien.

Eine Wiederherstellung bringt all dies zurück, mit demselben Hostnamen und Arbeitsspeicher. Das
Passwort von `superadmin` kommt ebenfalls zurück. Ein Klonen oder ein Verschieben kopiert die
Instanz mit denselben Einstellungen, einschließlich des Hostnamens.

Let's Encrypt ist nach einer Wiederherstellung, einem Klonen oder einem Verschieben immer
deaktiviert, weil der DNS-Eintrag möglicherweise noch nicht auf den Knoten zeigt. Aktivieren
Sie es in **Einstellungen** wieder, sobald der Eintrag auf den Knoten zeigt.

Ein Klon oder eine Wiederherstellung neben dem Original antwortet unter demselben Hostnamen wie
die Quelle. Ändern Sie den Hostnamen einer der beiden Instanzen oder entfernen Sie die nicht
benötigte Instanz.

## Migration von einer Bare-Metal-Installation

Diese Schritte migrieren eine bestehende XWiki-Instanz, die aus den Debian/Ubuntu-Paketen
(`xwiki-tomcat9-mysql` und Verwandte) installiert wurde, in dieses Modul. Das Modul führt ein
neueres XWiki-Release aus als die meisten Bare-Metal-Instanzen. Die Migration besteht daher aus
einer Datenübernahme, gefolgt von einem In-Place-Upgrade, das XWiki selbst durchführt.

Das Verfahren setzt voraus, dass die Quellinstanz Anhänge im Dateisystem speichert, was der
Standard ist (`xwiki.store.attachment.hint=file`). Prüfen Sie vor dem Start den Ort des
permanenten Verzeichnisses:

```bash
grep -i permanentDirectory /etc/xwiki/xwiki.properties
```

XWiki darf nicht zuerst gegen eine leere Datenbank gestartet werden: Das Modul wird
installiert, beide Volumes werden durch die Quelldaten ersetzt, und erst dann wird die Instanz
über HTTP aufgerufen, damit der Distribution Wizard sie aktualisieren kann.

### 1. Die Quellinstanz exportieren

Führen Sie dies auf dem alten Server aus. Der Datenbank-Dump kann erstellt werden, während das
Wiki noch Anfragen bedient. Erstellen Sie zuerst den Dump der Datenbank und archivieren Sie
unmittelbar danach die Dateien, damit ein dazwischen hochgeladener Anhang als harmlose
verwaiste Datei endet und nicht als defekter Anhang.

```bash
mysqldump --single-transaction --quick \
  --add-drop-database --databases xwiki \
  --default-character-set=utf8mb4 --skip-dump-date \
  --no-tablespaces --set-gtid-purged=OFF > xwiki.sql

tar czf xwiki-data.tar.gz \
  --owner=0 --group=0 --numeric-owner \
  --exclude='data/store/solr' --exclude='data/jobs' \
  --exclude='data/cache' --exclude='data/tmp' --exclude='data/logs' \
  -C /var/lib/xwiki data
```

Der Dump **muss** `xwiki.sql` heißen: Diesen Dateinamen erwartet die
Wiederherstellungsaktion, die in Schritt 4 verwendet wird.

`--no-tablespaces` und `--set-gtid-purged=OFF` sind Optionen, die es nur bei MySQL gibt. Lassen
Sie sie weg, wenn die Quelle MariaDB verwendet. `--owner=0 --group=0 --numeric-owner` ist
wichtig: Die Quelldateien gehören dem Benutzer `tomcat`, und das Beibehalten dieser numerischen
IDs würde ein permanentes Verzeichnis erzeugen, in das der rootless Container nicht schreiben
kann.

Die ausgeschlossenen Verzeichnisse baut XWiki beim nächsten Start neu auf. Den Solr-Index
wegzulassen ist Absicht, denn er wird für die neue Version von Grund auf neu aufgebaut. Das
Ausschließen verhindert außerdem, dass `tar` an Dateien scheitert, die die laufende Instanz
gerade schreibt.

Plausibilitätsprüfungen vor dem Übertragen der Archive:

```bash
tail -1 xwiki.sql                                   # "-- Dump completed"
grep -c '_0900_' xwiki.sql                          # must be 0
tar tzf xwiki-data.tar.gz | grep -c 'data/store/file/'
tar tzf xwiki-data.tar.gz | grep -c 'data/extension/'
```

Eine Anzahl von `_0900_`, die nicht null ist, bedeutet, dass die Quelle eine
MySQL-8-Kollation verwendet, die MariaDB nicht kennt. XWiki verlangt ohnehin eine binäre
Kollation, ersetzen Sie diese Vorkommen daher vor dem Import durch `utf8mb4_bin`:

```bash
sed -i 's/utf8mb4_0900_ai_ci/utf8mb4_bin/g; s/utf8mb4_0900_as_cs/utf8mb4_bin/g' xwiki.sql
```

Kopieren Sie `xwiki.sql` und `xwiki-data.tar.gz` auf den NS8-Knoten.

### 2. Das Modul installieren und konfigurieren

Verwenden Sie den FQDN, unter dem das Wiki bereitgestellt werden soll:

```bash
add-module ghcr.io/stephdl/xwiki:latest 1

api-cli run configure-module --agent module/xwiki1 --data - <<'EOF'
{"host":"wiki.example.org","lets_encrypt":true,"java_heap_mb":3072,"superadmin_password":"Choose,Your0wn"}
EOF
```

Wählen Sie ein echtes `superadmin_password`: Es ist das Konto, das in Schritt 6 verwendet wird.

Geben Sie der JVM etwas Spielraum: Die Schemamigrationen und die anschließende vollständige
Neuindizierung durch Solr sind die speicherhungrigsten Momente im Leben der Instanz. Der Wert
kann mit einem zweiten Aufruf von `configure-module` wieder gesenkt werden, sobald die
Migration abgeschlossen ist.

### 3. Die Instanz anhalten und beide Volumes löschen

```bash
runagent -m xwiki1
systemctl --user stop xwiki.service
podman volume rm mysql-data xwiki-data
```

Beide Volumes müssen als Paar ersetzt werden. Die Datenbank verzeichnet, welche Erweiterungen
installiert sind, und `extension/repository` im permanenten Verzeichnis enthält deren
Artefakte: Wird der frisch installierte Zustand mit den Quelldaten vermischt, werden
Erweiterungen auf der einen Seite referenziert und fehlen auf der anderen, wodurch der
Distribution Wizard auf schwer nachvollziehbare Weise scheitert.

Das Entfernen von `mysql-data` ist auch das, was den nächsten Schritt überhaupt ermöglicht: Der
Entry Point von MariaDB führt die Skripte aus `docker-entrypoint-initdb.d` nur aus, wenn er ein
leeres Datenverzeichnis initialisiert.

### 4. Die Datenbank wiederherstellen

`xwiki.sql` muss sich im Verzeichnis `$AGENT_STATE_DIR` befinden:

```bash
runagent -m xwiki1
cp /path/to/xwiki.sql .
../actions/restore-module/40restore_database
```

Die Aktion verschiebt `xwiki.sql` nach `initdb.d/`, startet einen Wegwerf-Container mit MariaDB
auf dem Volume `mysql-data`, spielt den Dump ein und fährt sauber herunter. Da die Dateien in
alphabetischer Reihenfolge eingelesen werden, läuft das moduleigene `init.sql` vor dem Dump,
und sein globales `GRANT` übersteht das im Dump enthaltene `DROP DATABASE`. XWiki benötigt das
Privileg `PROCESS`, das ein auf ein Schema beschränktes Grant nicht gewähren würde.

### 5. Das permanente Verzeichnis wiederherstellen

```bash
podman volume create xwiki-data
podman volume import xwiki-data /path/to/xwiki-data.tar.gz
```

Das Volume ist unter `/usr/local/xwiki` eingebunden, und das Archiv enthält `data/` in seiner
Wurzel, sodass die Dateien in `/usr/local/xwiki/data` landen, genau dort, wo das Image das
permanente Verzeichnis erwartet.

Wenn die Quellinstanz selbst containerisiert war, stellen Sie sicher, dass das Archiv keine
`hibernate.cfg.xml`, `xwiki.cfg` oder `xwiki.properties` in der Wurzel von `data/` enthält. Der
Entry Point des Images kopiert diese Dateien bei jedem Start über `WEB-INF`, und eine veraltete
`hibernate.cfg.xml` würde die neue Instanz auf die alte Datenbank zeigen lassen.

### 6. XWiki sich selbst aktualisieren lassen

Lassen Sie den FQDN auf den NS8-Knoten zeigen und starten Sie dann die Instanz:

```bash
systemctl --user start xwiki.service
```

Der erste Start spielt die Schemamigrationen von XWiki zwischen der Quellversion und der von
diesem Modul ausgelieferten Version ein. Bei einem Wiki mit langer Historie dauert das eine
Weile; unterbrechen Sie den Vorgang nicht.

Öffnen Sie dann `https://wiki.example.org` und melden Sie sich als `superadmin` an, mit dem in
Schritt 2 gewählten Passwort (siehe [Erste Anmeldung](#erste-anmeldung)). XWiki erkennt, dass der
Wiki-Inhalt zu einer älteren Distribution gehört, und bietet an, das Flavor zu aktualisieren.
Nehmen Sie das Angebot an und prüfen Sie die gemeldeten Seitenkonflikte, statt sich nur
durchzuklicken. Auf der Quellinstanz angepasste Seiten sind diejenigen, die eine Entscheidung
erfordern.

Wenn der Assistent abgeschlossen ist, gehen Sie zu **Administration → Erweiterungen** und
kümmern Sie sich um jede Erweiterung, die noch als ungültig gemeldet wird. Erweiterungen, die
seit der Quellversion Teil von XWiki Standard geworden sind, wie die CKEditor-Integration,
werden vom Assistenten behandelt, sind aber auch die Stellen, an denen Merge-Konflikte am
wahrscheinlichsten sind.

### Hinweis zum Kontextpfad

Die Debian-Pakete stellen das Wiki unter `/xwiki` bereit, während dieses Modul es im Kontext
`ROOT` bereitstellt:

```
before:  https://old.example.org/xwiki/bin/view/Main/WebHome
after:   https://wiki.example.org/bin/view/Main/WebHome
```

In der Datenbank gespeicherte Seitenverweise sind nicht betroffen, aber Lesezeichen, externe
Links und jede fest im Seiteninhalt eingetragene absolute URL werden nicht mehr funktionieren.
Zählen Sie diese vor der Migration:

```sql
SELECT COUNT(*) FROM xwikidoc WHERE XWD_CONTENT LIKE '%/xwiki/bin/%';
```

## Deinstallation

```sh
remove-module --no-preserve xwiki1
```

Damit werden das Wiki und seine Daten entfernt. Erstellen Sie vorher ein Backup, falls Sie es
noch brauchen könnten.

## Fehlerbehebung

**Das Passwort von `superadmin` ist verloren.** Legen Sie in **Einstellungen** ein neues fest.
Es wird nie wieder angezeigt.

**Das Wiki zeigt nach einer Änderung des Hostnamens keinen Stil oder defekte Seiten.** XWiki
bildet seine Links aus dem in **Einstellungen** festgelegten Hostnamen. Speichern Sie dort den
richtigen Namen. Das Modul startet XWiki dann neu.

**XWiki ist langsam oder bricht mit Speicherfehlern (out-of-memory) ab.** Erhöhen Sie die
JVM-Heap-Größe, siehe [Arbeitsspeicher](#arbeitsspeicher).

### In die Instanz schauen

Die Befehle laufen in der Agent-Umgebung der Instanz. Um sie zu betreten:

```bash
runagent -m xwiki1
```

Laufende Container prüfen:

```bash
podman ps
```

Beispiel:

```
CONTAINER ID  IMAGE                                    COMMAND               CREATED        STATUS        NAMES
...           localhost/podman-pause:...               ...                   9 minutes ago  Up 9 minutes  xwiki-infra
...           docker.io/xwiki:18.10.0-mariadb-tomcat  catalina.sh run       9 minutes ago  Up 9 minutes  xwiki-app
...           docker.io/mariadb:11.4.14                --character-set-...   9 minutes ago  Up 9 minutes  mariadb-app
```

Die Umgebung im XWiki-Container ansehen:

```bash
podman exec xwiki-app env
```

Eine Shell öffnen:

```bash
podman exec -ti xwiki-app bash
```

Protokolle von XWiki:

```bash
podman logs -f xwiki-app
```
