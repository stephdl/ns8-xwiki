# Architettura

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · **Italiano** · [Deutsch](../de/architecture.md)

Come funziona ns8-xwiki al suo interno. Per l'installazione e l'uso quotidiano, vedere il
[README](../../README.it.md).

## Rete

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

Il pod pubblica Tomcat solo su `127.0.0.1:TCP_PORT`. Traefik è l'unica via di accesso, e
`configure-module` crea la sua route con un reindirizzamento da HTTP a HTTPS.

Il pod usa slirp4netns con `allow_host_loopback=true` e associa il nome host `accountprovider` a
`10.0.2.2`, l'host visto dal pod. XWiki può raggiungere il proxy LDAP NS8 di un dominio utenti
sull'host senza alcuna regola del firewall. Il modulo non configura LDAP né SMTP: impostarli
nell'amministrazione di XWiki dopo l'installazione.

XWiki e MariaDB condividono la rete del pod, quindi XWiki raggiunge il database su `127.0.0.1`.

## Componenti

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

`create-module` scrive `passwords.env` con tre password casuali, con permessi 0600. Copia
`sql/init.sql` in `state/initdb.d`, così l'utente `xwiki` del database può creare gli schemi dei
sotto-wiki. Estrae inoltre dall'immagine XWiki i file predefiniti `xwiki.cfg` e
`xwiki.properties` nello stato. Il modulo poi modifica questi file sul posto e non li riscrive
mai da zero, quindi le modifiche fatte a mano restano.

A ogni avvio di `xwiki-app`, due script aggiornano questi file:

- `generate-xwiki-properties` aggiunge `extension.repositories` quando manca, così l'Extension
  Manager può raggiungere il repository Maven di XWiki e il registro delle estensioni.
- `generate-xwiki-cfg` imposta `xwiki.home` a `https://TRAEFIK_HOST/`. Senza questa
  impostazione, i link CSS e JavaScript puntano al backend Tomcat e il browser non può
  caricarli. Scrive `xwiki.superadminpassword` a partire da `passwords.env`, con l'escape per un
  file di proprietà Java, e mantiene `xwiki.cfg` con permessi 0600. Aggiunge anche l'elenco
  predefinito dei plugin quando `xwiki.cfg` non ne ha. Succede solo quando `create-module` non è
  riuscito a estrarre il file dall'immagine: in quel caso lascia un file vuoto, e nulla lo
  estrae di nuovo in seguito.

### Unità systemd

Tutte le unità sono unità utente del modulo.

| Unità | Ruolo |
| --- | --- |
| `xwiki.service` | il pod rootless, pubblica `127.0.0.1:TCP_PORT` |
| `mariadb-app.service` | MariaDB, attende che risponda a un ping prima dell'avvio di XWiki |
| `xwiki-app.service` | Tomcat con XWiki, genera prima i file di configurazione |

## Password di superadmin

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

`superadmin` è il superutente integrato di XWiki, esterno al database. Il modulo non restituisce
mai la password. `get-configuration` indica solo se ne è stata scelta una, e Impostazioni mostra
un interruttore per cambiarla invece di un campo vuoto.

Un'istanza creata prima di questa impostazione non ha `SUPERADMIN_PASSWORD_SET`. L'hook
`update-module.d/10superadmin_password` lo imposta a `True` in quel caso, perché l'istanza
funziona già con una password casuale valida. Una nuova istanza riceve `False` da
`create-module`, quindi l'hook non la tocca.

## Backup e ripristino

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

Il backup contiene `state/xwiki.sql`, `state/passwords.env`, `state/xwiki.cfg`,
`state/xwiki.properties` e il volume `xwiki-data`
([state-include.conf](../../imageroot/etc/state-include.conf)). Il volume `mysql-data` è escluso:
il database viaggia come dump, eseguito con `--single-transaction` così XWiki resta in
esecuzione.

`passwords.env` torna con restic e non passa mai da Redis. `06copyenv` ripristina solo le
variabili non segrete. `40restore_database` importa il dump in `mysql-data` con un container
MariaDB temporaneo, senza rete, poi `50traefik` esegue `configure-module` con l'host e la
dimensione heap salvati. Questa chiamata crea di nuovo la route e avvia i servizi.

Una clonazione o uno spostamento copia lo stato e i volumi, poi chiama anch'essa
`configure-module`. Prende inoltre `SUPERADMIN_PASSWORD_SET` dall'origine, perché
`create-module` lo ha già impostato a `False` nella copia.

Tutte queste operazioni passano `lets_encrypt: false`: il record DNS potrebbe non puntare ancora
al nodo, e un certificato rifiutato farebbe fallire l'intero task. Una copia mantiene il nome
host dell'origine, e un'istanza mai configurata resta tale.

## Azioni

| Azione | Scopo |
| --- | --- |
| `create-module` | genera le password, copia `init.sql`, estrae `xwiki.cfg` e `xwiki.properties` dall'immagine |
| `configure-module` | valida l'host e la password, imposta la route Traefik, scrive le impostazioni, riavvia i servizi |
| `get-configuration` | host, Let's Encrypt, dimensione heap e `superadmin_password_set`, mai una password |
| `restore-module` | ripristina le variabili e il database, poi esegue `configure-module` senza Let's Encrypt |
| `clone-module` | esegue `configure-module` con l'host e la dimensione heap dell'origine, senza Let's Encrypt |
| `destroy-module` | solo un segnaposto, vedere NethServer/dev#7058 |

`update-module.d` contiene due hook: `10superadmin_password`, descritto sopra, e `20restart`,
che riavvia i servizi già in esecuzione.
