# Guida per l'amministratore

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · **Italiano** · [Deutsch](../de/admin-guide.md)

Questa guida è per l'amministratore NS8 che installa e gestisce il modulo. Il funzionamento
interno del modulo è descritto in [architettura](architecture.md). Per l'uso quotidiano del wiki
in sé, vedere la [documentazione di XWiki](https://www.xwiki.org/xwiki/bin/view/Documentation/).

Gli esempi usano l'istanza `xwiki1`.

## Installazione

```sh
add-module ghcr.io/stephdl/xwiki:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `xwiki1`.

## Pagine del modulo

**Stato** mostra i servizi, le immagini e i volumi dell'istanza, e il nodo su cui è in
esecuzione. Un servizio fermo o in errore compare lì. **Riavvia applicazione** riavvia
l'istanza, e il wiki non è disponibile per un breve periodo.

**Impostazioni** contiene il nome host, il certificato Let's Encrypt, la password di
`superadmin` e la memoria di XWiki. **Salva** resta in fondo allo schermo e indica i campi
rifiutati.

**Informazioni** mostra la versione del modulo e la versione di XWiki che esegue.

## Prima configurazione

In **Impostazioni**, impostare il nome host del wiki, per esempio `wiki.example.org`. Il suo
record DNS deve puntare al nodo. Attivare **Richiedi certificato LE** solo quando il nome è
raggiungibile da Internet sulla porta 80.

Scegliere la password di `superadmin` nella stessa pagina. Serve per il primo accesso.

Salvare. Il modulo crea la route in Traefik e riavvia XWiki. Lo stesso si può fare dalla riga di
comando, vedere [Configurazione](../../README.it.md#configurazione) nel README.

### Memoria

La **Dimensione heap JVM** imposta la memoria di XWiki, da 1024 a 8192 MB, 1024 per
impostazione predefinita. Aumentarla quando XWiki è lento o i suoi log mostrano errori di
memoria esaurita. Lasciare spazio per MariaDB e per gli altri moduli del nodo.

## Primo accesso

Una nuova istanza è vuota. Alla prima visita XWiki apre il Distribution Wizard (procedura
guidata di distribuzione), che installa il flavor XWiki Standard. Accedere come `superadmin` per
eseguirlo.

`superadmin` è il superutente integrato di XWiki. Non è salvato nel database. Scegliere la sua
password nella pagina Impostazioni, oppure con il parametro `superadmin_password` di
`configure-module`. Il modulo la conserva in `state/passwords.env` e la scrive in `xwiki.cfg` a
ogni avvio. Non viene mai mostrata: se viene persa, impostarne una nuova da Impostazioni.

Finché non viene scelta una password, `superadmin` mantiene la password casuale generata
all'installazione. Anche un'istanza aggiornata dalla 1.1.4 o precedente mantiene la sua password
casuale, e Impostazioni propone solo di cambiarla. Se necessario, leggerla dal nodo:

```bash
runagent -m xwiki1 grep XWIKI_SUPERADMIN_PASSWORD passwords.env
```

Finché il flavor non è installato, i membri di `XWikiAdminGroup` non hanno diritti di
amministrazione: è il flavor a concederli. Terminata la procedura guidata, creare il proprio
account amministratore e usare `superadmin` solo per recuperare l'accesso.

## Accesso con il dominio utenti

Il modulo non collega XWiki a un dominio utenti. Farlo a mano nell'amministrazione di XWiki,
dopo l'installazione del flavor, con l'estensione
[LDAP Authenticator](https://extensions.xwiki.org/xwiki/bin/view/Extension/LDAP/Authenticator/).
Da XWiki, il proxy LDAP NS8 del nodo risponde sul nome host `accountprovider`.

Durante l'operazione, tenere a portata di mano la password di `superadmin`. Un'impostazione LDAP
errata può bloccare tutti gli utenti del dominio, e `superadmin` funziona comunque perché non
passa da LDAP.

## Backup, ripristino e clonazione

Il backup NS8 del modulo contiene il database, come dump eseguito mentre XWiki è in esecuzione,
il volume `xwiki-data` con gli allegati e le estensioni, e i file di configurazione.

Un ripristino li riporta tutti, con lo stesso nome host e la stessa memoria. Torna anche la
password di `superadmin`. Una clonazione o uno spostamento copia l'istanza con le stesse
impostazioni, nome host compreso.

Let's Encrypt è sempre disattivato dopo un ripristino, una clonazione o uno spostamento, perché
il record DNS potrebbe non puntare ancora al nodo. Riattivarlo in **Impostazioni** quando vi
punta.

Un clone, o un ripristino accanto all'originale, risponde sullo stesso nome host dell'origine.
Cambiare il nome host di uno dei due, oppure rimuovere quello che non serve.

## Migrazione da un'installazione bare metal

Questi passaggi migrano nel modulo un'istanza XWiki esistente installata dai pacchetti
Debian/Ubuntu (`xwiki-tomcat9-mysql` e affini). Il modulo esegue una release di XWiki più
recente della maggior parte delle istanze bare metal, quindi la migrazione è uno spostamento dei
dati seguito da un aggiornamento sul posto eseguito da XWiki stesso.

La procedura presuppone che l'istanza di origine salvi gli allegati sul filesystem, che è il
comportamento predefinito (`xwiki.store.attachment.hint=file`). Prima di iniziare, verificare la
posizione della directory permanente:

```bash
grep -i permanentDirectory /etc/xwiki/xwiki.properties
```

XWiki non va avviato prima su un database vuoto: si installa il modulo, si
sostituiscono entrambi i volumi con i dati di origine, e solo allora si raggiunge l'istanza via
HTTP, così che il Distribution Wizard possa aggiornarla.

### 1. Esportare l'istanza di origine

Eseguire questa operazione sul vecchio server. Il dump del database si può eseguire mentre il
wiki sta ancora servendo richieste. Eseguire prima il dump del database e archiviare i file
subito dopo, così che un allegato caricato nel frattempo diventi un innocuo file orfano invece
di un allegato danneggiato.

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

Il dump **deve** chiamarsi `xwiki.sql`: è il nome di file atteso dall'azione di ripristino usata
al passaggio 4.

`--no-tablespaces` e `--set-gtid-purged=OFF` sono opzioni solo di MySQL. Ometterle se l'origine
usa MariaDB. `--owner=0 --group=0 --numeric-owner` è importante: i file di origine appartengono
all'utente `tomcat`, e conservare quegli ID numerici produrrebbe una directory permanente su cui
il container rootless non può scrivere.

Le directory escluse vengono ricostruite da XWiki al successivo avvio. L'esclusione dell'indice
Solr è voluta, perché viene ricostruito da zero sulla nuova versione, e l'esclusione di queste
directory evita anche che `tar` fallisca su file che l'istanza in produzione sta scrivendo.

Controlli di coerenza prima di trasferire gli archivi:

```bash
tail -1 xwiki.sql                                   # "-- Dump completed"
grep -c '_0900_' xwiki.sql                          # must be 0
tar tzf xwiki-data.tar.gz | grep -c 'data/store/file/'
tar tzf xwiki-data.tar.gz | grep -c 'data/extension/'
```

Un conteggio di `_0900_` diverso da zero significa che l'origine usa una collation di MySQL 8
che MariaDB non conosce. XWiki richiede comunque una collation binaria, quindi riscrivere quelle
occorrenze in `utf8mb4_bin` prima dell'importazione:

```bash
sed -i 's/utf8mb4_0900_ai_ci/utf8mb4_bin/g; s/utf8mb4_0900_as_cs/utf8mb4_bin/g' xwiki.sql
```

Copiare `xwiki.sql` e `xwiki-data.tar.gz` sul nodo NS8.

### 2. Installare e configurare il modulo

Usare l'FQDN su cui il wiki sarà pubblicato:

```bash
add-module ghcr.io/stephdl/xwiki:latest 1

api-cli run configure-module --agent module/xwiki1 --data - <<'EOF'
{"host":"wiki.example.org","lets_encrypt":true,"java_heap_mb":3072,"superadmin_password":"Choose,Your0wn"}
EOF
```

Scegliere una vera `superadmin_password`: è l'account usato al passaggio 6.

Dare un po' di margine alla JVM: le migrazioni dello schema e la successiva reindicizzazione
completa di Solr sono i momenti di maggior consumo di memoria nella vita dell'istanza. Il valore
si può ridurre di nuovo con una seconda chiamata a `configure-module` a migrazione terminata.

### 3. Fermare l'istanza ed eliminare entrambi i volumi

```bash
runagent -m xwiki1
systemctl --user stop xwiki.service
podman volume rm mysql-data xwiki-data
```

Entrambi i volumi vanno sostituiti insieme. Il database registra quali estensioni sono
installate, e `extension/repository` dentro la directory permanente contiene i relativi
artefatti: mescolare lo stato appena installato con i dati di origine lascia estensioni
referenziate da un lato e mancanti dall'altro, e questo fa fallire il Distribution Wizard in
modi poco chiari.

La rimozione di `mysql-data` è anche ciò che permette al passaggio successivo di funzionare:
l'entry point di MariaDB esegue gli script di `docker-entrypoint-initdb.d` solo quando
inizializza una directory dei dati vuota.

### 4. Ripristinare il database


`xwiki.sql` deve trovarsi nella directory `$AGENT_STATE_DIR`:

```bash
runagent -m xwiki1
cp /path/to/xwiki.sql .
../actions/restore-module/40restore_database
```

L'azione sposta `xwiki.sql` in `initdb.d/`, avvia un container MariaDB temporaneo sul volume
`mysql-data`, riesegue il dump e si arresta correttamente. Poiché i file vengono eseguiti in
ordine alfabetico, l'`init.sql` del modulo viene eseguito prima del dump e il suo `GRANT`
globale sopravvive al `DROP DATABASE` contenuto nel dump. XWiki richiede il privilegio
`PROCESS`, che un grant limitato a uno schema non fornirebbe.

### 5. Ripristinare la directory permanente

```bash
podman volume create xwiki-data
podman volume import xwiki-data /path/to/xwiki-data.tar.gz
```

Il volume è montato su `/usr/local/xwiki`, e l'archivio contiene `data/` nella sua radice,
quindi i file finiscono in `/usr/local/xwiki/data`, esattamente dove l'immagine si aspetta la
directory permanente.

Se anche l'istanza di origine era in un container, assicurarsi che l'archivio non contenga
`hibernate.cfg.xml`, `xwiki.cfg` o `xwiki.properties` nella radice di `data/`. L'entry point
dell'immagine copia quei file sopra `WEB-INF` a ogni avvio, e un `hibernate.cfg.xml` obsoleto
punterebbe la nuova istanza al vecchio database.

### 6. Lasciare che XWiki si aggiorni

Puntare l'FQDN al nodo NS8, poi avviare l'istanza:

```bash
systemctl --user start xwiki.service
```

Il primo avvio esegue le migrazioni dello schema di XWiki tra la versione di origine e quella
fornita da questo modulo. Su un wiki con una lunga storia richiede tempo; non interromperlo.

Aprire poi `https://wiki.example.org` e accedere come `superadmin`, con la password scelta al
passaggio 2 (vedere [Primo accesso](#primo-accesso)). XWiki rileva che il contenuto del wiki
appartiene a una distribuzione più vecchia e propone di aggiornare il flavor. Accettare e
rivedere i conflitti di pagina segnalati invece di procedere senza leggere: le pagine
personalizzate sull'istanza di origine sono quelle che richiedono una decisione.

Terminata la procedura guidata, andare in **Administration → Extensions** (Amministrazione →
Estensioni) e risolvere ogni estensione ancora segnalata come non valida. Le estensioni
diventate parte di XWiki Standard dopo la versione di origine, come l'integrazione di CKEditor,
sono gestite dalla procedura guidata ma sono anche i punti in cui i conflitti di unione sono più
probabili.

### Nota sul context path

I pacchetti Debian pubblicano il wiki sotto `/xwiki`, mentre questo modulo lo distribuisce nel
contesto `ROOT`:

```
before:  https://old.example.org/xwiki/bin/view/Main/WebHome
after:   https://wiki.example.org/bin/view/Main/WebHome
```

I riferimenti alle pagine salvati nel database non ne risentono, ma i segnalibri, i link esterni
e ogni URL assoluto scritto nel contenuto delle pagine smetteranno di funzionare. Contarli prima
della migrazione:

```sql
SELECT COUNT(*) FROM xwikidoc WHERE XWD_CONTENT LIKE '%/xwiki/bin/%';
```

## Disinstallazione

```sh
remove-module --no-preserve xwiki1
```

Questo rimuove il wiki e i suoi dati. Eseguire prima un backup se potrebbero servire.

## Risoluzione dei problemi

**La password di `superadmin` è andata persa.** Impostarne una nuova in **Impostazioni**. Non viene mai
mostrata.

**Il wiki appare senza stile o con pagine rotte dopo un cambio di nome host.** XWiki costruisce
i suoi link a partire dal nome host impostato in **Impostazioni**. Salvare lì il nome corretto.
Il modulo riavvia XWiki.

**XWiki è lento o si ferma con errori di memoria esaurita.** Aumentare la dimensione heap della
JVM, vedere [Memoria](#memoria).

### Guardare dentro l'istanza

I comandi vengono eseguiti nell'ambiente dell'agente dell'istanza. Per entrarvi:

```bash
runagent -m xwiki1
```

Controllare i container in esecuzione:

```bash
podman ps
```

Esempio:

```
CONTAINER ID  IMAGE                                    COMMAND               CREATED        STATUS        NAMES
...           localhost/podman-pause:...               ...                   9 minutes ago  Up 9 minutes  xwiki-infra
...           docker.io/xwiki:18.10.0-mariadb-tomcat  catalina.sh run       9 minutes ago  Up 9 minutes  xwiki-app
...           docker.io/mariadb:11.4.14                --character-set-...   9 minutes ago  Up 9 minutes  mariadb-app
```

Esaminare le variabili d'ambiente nel container XWiki:

```bash
podman exec xwiki-app env
```

Aprire una shell:

```bash
podman exec -ti xwiki-app bash
```

Log di XWiki:

```bash
podman logs -f xwiki-app
```
