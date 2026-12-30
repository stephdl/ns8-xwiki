# ns8-xwiki

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · **Italiano** · [Deutsch](README.de.md)

Modulo [XWiki](https://www.xwiki.org/) per
[NethServer 8](https://github.com/NethServer/ns8-core).

Esegue XWiki (versione MariaDB/Tomcat) in un pod Podman rootless insieme a MariaDB 11.4. Il pod
usa la rete slirp4netns, così XWiki può raggiungere il provider di account LDAP di NS8 sull'host
senza regole aggiuntive del firewall.

## Sponsor

Il porting di XWiki su NethServer 8 è stato finanziato da
[Constance Associés](https://www.constance-associes.fr/). Il nostro ringraziamento va a Nicolas
Braun, che ha sponsorizzato il lavoro e ha chiesto che fosse pubblicato con licenza
GPL-3.0-or-later invece di restare privato, così che chiunque possa eseguirlo, studiarlo e
migliorarlo.

## Architettura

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

| Container | Immagine |
|-----------|-------|
| `xwiki-app` | `docker.io/xwiki`, versione MariaDB/Tomcat |
| `mariadb-app` | `docker.io/mariadb` |

I tag esatti sono in [build-images.sh](build-images.sh). Vedere
[docs/architecture.md](docs/it/architecture.md) per la rete, i file di configurazione, la password
di superadmin e il backup.

## Documentazione

- [Guida per l'amministratore](docs/it/admin-guide.md): configurare il modulo, primo accesso,
  accesso con il dominio utenti, backup e ripristino, migrazione da un'installazione bare metal,
  risoluzione dei problemi.
- [Architettura](docs/it/architecture.md): rete, file di configurazione, password di superadmin,
  backup, unità e azioni.

## Installazione

```
add-module ghcr.io/stephdl/xwiki:latest 1
```

Esempio di output:

```json
{"module_id":"xwiki1","image_name":"xwiki","image_url":"ghcr.io/stephdl/xwiki:latest"}
```

## Configurazione

L'istanza del modulo si chiama `xwiki1`. Eseguire `configure-module`:

```bash
api-cli run configure-module --agent module/xwiki1 --data - <<EOF
{
  "host": "xwiki.domain.com",
  "lets_encrypt": false,
  "java_heap_mb": 1024
}
EOF
```

Parametri:

| Parametro | Tipo | Descrizione |
|-----------|------|-------------|
| `host` | string | FQDN di XWiki (per esempio `xwiki.domain.com`) |
| `lets_encrypt` | bool | Richiede un certificato Let's Encrypt |
| `java_heap_mb` | int | Heap massimo della JVM in MB (1024–8192, predefinito 1024) |
| `superadmin_password` | string | Nuova password dell'account `superadmin`. Ometterlo per mantenere quella attuale. Almeno 8 caratteri con lettere minuscole e maiuscole, un numero e un simbolo. Nessuno spazio all'inizio o alla fine, nessun carattere di controllo |

Il comando configura Traefik e riavvia XWiki con le nuove impostazioni.

Rileggere la configurazione con:

```bash
api-cli run get-configuration --agent module/xwiki1
```

Proseguire con [Primo accesso](docs/it/admin-guide.md#primo-accesso) nella guida per
l'amministratore.

## Test

Il runner dei test si trova in `ns8-github-actions`, condiviso da tutti i moduli. Installarlo una
sola volta:

    curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
    install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin

Poi, da questa directory:

    run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/xwiki:latest

Aggiungere `RUN_UI_TESTS=true` per eseguire anche i casi con tag `ui`, che salvano le schermate
delle pagine del modulo di cluster-admin in `tests/outputs/browser/screenshot/`.

I test si trovano in `tests/xwiki.robot` (Robot Framework). Vengono eseguiti in ordine:
installazione → configurazione → verifica → disinstallazione.

I test unitari dello script `generate-xwiki-cfg` si trovano in `tests/unit/`. Richiedono solo
podman:

    tests/unit/run.sh

Vengono eseguiti su Python 3.11 e 3.13, le versioni del core NS8, e la CI li esegue prima della
build dell'immagine.

## Traduzioni

L'interfaccia è tradotta in inglese, francese, italiano, tedesco, spagnolo, portoghese,
portoghese brasiliano e basco, in `ui/public/i18n/<lang>/translation.json`. Questo README e le
pagine di `docs/` sono tradotti in francese, spagnolo, italiano e tedesco, in `README.<lang>.md`
e `docs/<lang>/`.
