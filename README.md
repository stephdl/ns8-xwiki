# ns8-xwiki

**English** · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

[XWiki](https://www.xwiki.org/) module for [NethServer 8](https://github.com/NethServer/ns8-core).

Runs XWiki (MariaDB/Tomcat flavour) as a rootless Podman pod alongside
MariaDB 11.4. The pod uses slirp4netns networking so XWiki can reach the NS8
LDAP account provider on the host without any extra firewall rules.

## Sponsor

The port of XWiki to NethServer 8 was funded by
[Constance Associés](https://www.constance-associes.fr/). Our thanks go to
Nicolas Braun, who sponsored the work and asked for it to be published under
the GPL-3.0-or-later rather than kept private, so that anyone can run, study
and improve it.

## Architecture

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
| `xwiki-app` | `docker.io/xwiki` MariaDB/Tomcat flavour |
| `mariadb-app` | `docker.io/mariadb` |

The exact tags are in [build-images.sh](build-images.sh). See
[docs/architecture.md](docs/architecture.md) for the network, the configuration files,
the superadmin password and the backup.

## Documentation

- [Admin guide](docs/admin-guide.md): configure the module, first login, user domain login,
  backup and restore, migration from a bare metal installation, troubleshooting.
- [Architecture](docs/architecture.md): network, configuration files, superadmin password,
  backup, units and actions.

## Install

```
add-module ghcr.io/stephdl/xwiki:latest 1
```

Example output:

```json
{"module_id":"xwiki1","image_name":"xwiki","image_url":"ghcr.io/stephdl/xwiki:latest"}
```

## Configure

Module instance is named `xwiki1`. Launch `configure-module`:

```bash
api-cli run configure-module --agent module/xwiki1 --data - <<EOF
{
  "host": "xwiki.domain.com",
  "lets_encrypt": false,
  "java_heap_mb": 1024
}
EOF
```

Parameters:

| Parameter | Type | Description |
|-----------|------|-------------|
| `host` | string | FQDN for XWiki (e.g. `xwiki.domain.com`) |
| `lets_encrypt` | bool | Request a Let's Encrypt certificate |
| `java_heap_mb` | int | JVM max heap in MB (1024–8192, default 1024) |
| `superadmin_password` | string | New password of the `superadmin` account. Omit to keep the current one. At least 8 characters with lowercase and uppercase letters, a number and a symbol. No space at the start or end, no control characters |

The command configures Traefik and restarts XWiki with the new settings.

Read the configuration back with:

```bash
api-cli run get-configuration --agent module/xwiki1
```

Next, see [First login](docs/admin-guide.md#first-login) in the admin guide.

## Testing

The runner lives in `ns8-github-actions`, shared by every module. Install it once:

    curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
    install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin

Then, from this directory:

    run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/xwiki:latest

Add `RUN_UI_TESTS=true` to also run the cases tagged `ui`, which capture the
module pages of cluster-admin in `tests/outputs/browser/screenshot/`.

Tests are in `tests/xwiki.robot` (Robot Framework). They run in order:
install → configure → verify → uninstall.

Unit tests of the `generate-xwiki-cfg` script are in `tests/unit/`. They need only podman:

    tests/unit/run.sh

They run on Python 3.11 and 3.13, the versions of the NS8 core, and the CI runs them before the image build.

## Translations

The UI is translated into English, French, Italian, German, Spanish, Portuguese, Brazilian
Portuguese and Basque, in `ui/public/i18n/<lang>/translation.json`. This README and the pages
of `docs/` are translated into French, Spanish, Italian and German, in `README.<lang>.md` and
`docs/<lang>/`.
