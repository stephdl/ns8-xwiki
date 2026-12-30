# Architecture

**English** · [Français](fr/architecture.md) · [Español](es/architecture.md) · [Italiano](it/architecture.md) · [Deutsch](de/architecture.md)

How ns8-xwiki works inside. For install and daily use, see the [README](../README.md).

## Network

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

The pod publishes Tomcat on `127.0.0.1:TCP_PORT` only. Traefik is the single way in, and
`configure-module` creates its route with an HTTP to HTTPS redirect.

The pod uses slirp4netns with `allow_host_loopback=true` and maps the host name
`accountprovider` to `10.0.2.2`, the host seen from the pod. XWiki can reach the NS8 LDAP
proxy of a user domain on the host without any firewall rule. The module does not configure
LDAP or SMTP: set them in the XWiki administration after the install.

XWiki and MariaDB share the pod network, so XWiki reaches the database on `127.0.0.1`.

## Components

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

`create-module` writes `passwords.env` with three random passwords, mode 0600. It copies
`sql/init.sql` into `state/initdb.d`, so the `xwiki` database user can create the schemas of
sub-wikis. It also extracts the default `xwiki.cfg` and `xwiki.properties` from the XWiki
image into the state. The module then edits these files in place and never rewrites them
from scratch, so changes made by hand survive.

At each start of `xwiki-app`, two scripts update these files:

- `generate-xwiki-properties` adds `extension.repositories` when it is missing, so the
  Extension Manager can reach the XWiki Maven repository and the extension registry.
- `generate-xwiki-cfg` sets `xwiki.home` to `https://TRAEFIK_HOST/`. Without it, CSS and
  JavaScript links point to the Tomcat backend and the browser cannot load them. It writes
  `xwiki.superadminpassword` from `passwords.env`, escaped for a Java properties file, and
  keeps `xwiki.cfg` in mode 0600. It also adds the default plugin list when `xwiki.cfg` has
  none. That happens only when `create-module` could not extract the file from the image: it
  then leaves an empty file, and nothing extracts it again later.

### Systemd units

All units are user units of the module.

| Unit | Role |
| --- | --- |
| `xwiki.service` | the rootless pod, publishes `127.0.0.1:TCP_PORT` |
| `mariadb-app.service` | MariaDB, waits until it answers a ping before XWiki starts |
| `xwiki-app.service` | Tomcat with XWiki, generates the configuration files first |

## Superadmin password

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

`superadmin` is the XWiki built-in super user, outside the database. The module never returns
the password. `get-configuration` only says whether one was chosen, and Settings shows a
toggle to change it instead of an empty field.

An instance created before this setting has no `SUPERADMIN_PASSWORD_SET`. The
`update-module.d/10superadmin_password` hook sets it to `True` there, because that instance
already runs with a working random password. A new instance gets `False` from
`create-module`, so the hook leaves it alone.

## Backup and restore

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

The backup holds `state/xwiki.sql`, `state/passwords.env`, `state/xwiki.cfg`,
`state/xwiki.properties` and the `xwiki-data` volume
([state-include.conf](../imageroot/etc/state-include.conf)). The `mysql-data` volume is left
out: the database travels as a dump, taken with `--single-transaction` so XWiki keeps running.

`passwords.env` comes back with restic and never goes through Redis. `06copyenv` restores only
the non secret variables. `40restore_database` imports the dump into `mysql-data` with a
temporary MariaDB container, without network, then `50traefik` runs `configure-module` with the
saved host and heap size. That call creates the route again and starts the services.

A clone or a move copies the state and the volumes, then calls `configure-module` too. It also
takes `SUPERADMIN_PASSWORD_SET` from the source, because `create-module` already set it to
`False` in the copy.

All of them pass `lets_encrypt: false`: the DNS record may not point to the node yet, and a
refused certificate would fail the whole task. A copy keeps the host name of its source, and an
instance that was never configured stays so.

## Actions

| Action | Purpose |
| --- | --- |
| `create-module` | generate the passwords, copy `init.sql`, extract `xwiki.cfg` and `xwiki.properties` from the image |
| `configure-module` | validate the host and the password, set the Traefik route, write the settings, restart the services |
| `get-configuration` | host, Let's Encrypt, heap size and `superadmin_password_set`, never a password |
| `restore-module` | restore the variables and the database, then run `configure-module` without Let's Encrypt |
| `clone-module` | run `configure-module` with the host and heap size of the source, without Let's Encrypt |
| `destroy-module` | placeholder only, see NethServer/dev#7058 |

`update-module.d` holds two hooks: `10superadmin_password`, described above, and `20restart`,
which restarts the services that are already running.
