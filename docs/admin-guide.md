# Admin guide

**English** · [Français](fr/admin-guide.md) · [Español](es/admin-guide.md) · [Italiano](it/admin-guide.md) · [Deutsch](de/admin-guide.md)

This guide is for the NS8 administrator who installs and runs the module. How the module
works inside is in [architecture](architecture.md). For the daily use of the wiki itself, see
the [XWiki documentation](https://www.xwiki.org/xwiki/bin/view/Documentation/).

The examples use the instance `xwiki1`.

## Install

```sh
add-module ghcr.io/stephdl/xwiki:latest 1
```

The output of the command returns the instance name, for example `xwiki1`.

## Pages of the module

**Status** shows the services, the images and the volumes of the instance, and the node it
runs on. A stopped or failed service appears there. **Restart application** restarts the
instance, the wiki is unavailable for a short time.

**Settings** holds the host name, the Let's Encrypt certificate, the `superadmin` password and
the memory of XWiki. **Save** stays at the bottom of the screen and names the refused fields.

**About** shows the module version and the XWiki version it runs.

## First configuration

In **Settings**, set the host name of the wiki, for example `wiki.example.org`. Its DNS record
must point to the node. Turn on **Let's Encrypt** only when the name is reachable from the
Internet on port 80.

Choose the `superadmin` password in the same page. You need it for the first login.

Save. The module creates the route in Traefik and restarts XWiki. The same can be done from the
command line, see [Configure](../README.md#configure) in the README.

### Memory

The **JVM heap size** sets the memory of XWiki, from 1024 to 8192 MB, 1024 by default. Raise
it when XWiki is slow or its logs show out-of-memory errors. Leave room for MariaDB and the
other modules of the node.

## First login

A new instance is empty. On the first visit XWiki opens the Distribution Wizard,
which installs the XWiki Standard flavor. Log in as `superadmin` to run it.

`superadmin` is the XWiki built-in super user. It is not stored in the database.
Choose its password in the Settings page, or with the `superadmin_password`
parameter of `configure-module`. The module keeps it in `state/passwords.env` and
writes it into `xwiki.cfg` at each start. It is never shown back: if it is lost,
set a new one from Settings.

Until a password is chosen, `superadmin` keeps the random password generated at
install time. An instance updated from 1.1.4 or older also keeps its random
password, and Settings only offers to change it. Read it from the node if needed:

```bash
runagent -m xwiki1 grep XWIKI_SUPERADMIN_PASSWORD passwords.env
```

Until the flavor is installed, members of `XWikiAdminGroup` have no admin rights:
the flavor is what grants them. Once the wizard is done, create your own admin
account and use `superadmin` only for recovery.

## User domain login

The module does not connect XWiki to a user domain. Do it by hand in the XWiki
administration, after the flavor is installed, with the
[LDAP Authenticator](https://extensions.xwiki.org/xwiki/bin/view/Extension/LDAP/Authenticator/)
extension. From XWiki, the NS8 LDAP proxy of the node answers on the host name
`accountprovider`.

Keep the `superadmin` password at hand while you do it. A wrong LDAP setting can lock every
domain user out, and `superadmin` still works because it does not go through LDAP.

## Backup, restore and clone

The NS8 backup of the module holds the database, as a dump taken while XWiki runs, the
`xwiki-data` volume with the attachments and the extensions, and the configuration files.

A restore brings all of them back, with the same host name and memory. The `superadmin`
password comes back too. A clone or a move copies the instance with the same settings, host
name included.

Let's Encrypt is always off after a restore, a clone or a move, because the DNS record may not
point to the node yet. Turn it on again in **Settings** once it does.

A clone, or a restore next to the original, answers on the same host name as its source. Change
the host name of one of them, or remove the one you do not need.

## Migrate from a bare metal installation

These steps migrate an existing XWiki instance installed from the Debian/Ubuntu
packages (`xwiki-tomcat9-mysql` and friends) into this module. The module runs a
newer XWiki release than most bare metal instances, so the migration is a data
move followed by an in-place upgrade performed by XWiki itself.

The procedure assumes the source instance stores attachments on the filesystem,
which is the default (`xwiki.store.attachment.hint=file`). Confirm the permanent
directory location before starting:

```bash
grep -i permanentDirectory /etc/xwiki/xwiki.properties
```

XWiki must not be started against an empty database first: the module is
installed, both volumes are replaced with the source data, and only then is the
instance reached over HTTP so that the Distribution Wizard can upgrade it.

### 1. Export the source instance

Run this on the old server. The database dump can be taken while the wiki is
still serving requests; dump the database first and archive the files
immediately afterwards, so that any attachment uploaded in between ends up as a
harmless orphan file rather than a broken attachment.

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

The dump **must** be named `xwiki.sql`: this is the file name expected by the
restore action used in step 4.

`--no-tablespaces` and `--set-gtid-purged=OFF` are MySQL-only options, drop them
if the source runs MariaDB. `--owner=0 --group=0 --numeric-owner` matters: the
source files belong to the `tomcat` user, and preserving those numeric IDs would
produce a permanent directory that the rootless container cannot write to.

The excluded directories are rebuilt by XWiki on the next start. Leaving out the
Solr index is deliberate (it is rebuilt from scratch against the new version)
and excluding them also avoids `tar` failing on files being written by the live
instance.

Sanity checks before transferring the archives:

```bash
tail -1 xwiki.sql                                   # "-- Dump completed"
grep -c '_0900_' xwiki.sql                          # must be 0
tar tzf xwiki-data.tar.gz | grep -c 'data/store/file/'
tar tzf xwiki-data.tar.gz | grep -c 'data/extension/'
```

A non-zero `_0900_` count means the source uses a MySQL 8 collation that MariaDB
does not know about. XWiki requires a binary collation anyway, so rewrite those
occurrences to `utf8mb4_bin` before importing:

```bash
sed -i 's/utf8mb4_0900_ai_ci/utf8mb4_bin/g; s/utf8mb4_0900_as_cs/utf8mb4_bin/g' xwiki.sql
```

Copy `xwiki.sql` and `xwiki-data.tar.gz` to the NS8 node.

### 2. Install and configure the module

Use the FQDN the wiki will be served on:

```bash
add-module ghcr.io/stephdl/xwiki:latest 1

api-cli run configure-module --agent module/xwiki1 --data - <<'EOF'
{"host":"wiki.example.org","lets_encrypt":true,"java_heap_mb":3072,"superadmin_password":"Choose,Your0wn"}
EOF
```

Choose a real `superadmin_password`: it is the account used in step 6.

Give the JVM some headroom: the schema migrations and the full Solr reindex that
follow are the most memory-hungry moments in the life of the instance. The value
can be lowered again with a second `configure-module` call once the migration is
over.

### 3. Stop the instance and drop both volumes

```bash
runagent -m xwiki1
systemctl --user stop xwiki.service
podman volume rm mysql-data xwiki-data
```

Both volumes have to be replaced as a pair. The database records which
extensions are installed, and `extension/repository` inside the permanent
directory holds their artifacts: mixing the freshly installed state with the
source data leaves extensions referenced on one side and missing on the other,
which makes the Distribution Wizard fail in obscure ways.

Removing `mysql-data` is also what allows the next step to work at all: the
MariaDB entry point only runs `docker-entrypoint-initdb.d` scripts when it
initialises an empty data directory.

### 4. Restore the database

`xwiki.sql` must be in the `$AGENT_STATE_DIR` directory:

```bash
runagent -m xwiki1
cp /path/to/xwiki.sql .
../actions/restore-module/40restore_database
```

The action moves `xwiki.sql` into `initdb.d/`, starts a throwaway MariaDB
container against the `mysql-data` volume, replays the dump and shuts down
cleanly. Because the files are sourced in alphabetical order, the module's own
`init.sql` runs before the dump and its global `GRANT` survives the
`DROP DATABASE` contained in the dump: XWiki needs the `PROCESS` privilege,
which a schema-scoped grant would not provide.

### 5. Restore the permanent directory

```bash
podman volume create xwiki-data
podman volume import xwiki-data /path/to/xwiki-data.tar.gz
```

The volume is mounted on `/usr/local/xwiki`, and the archive contains `data/` at
its root, so the files land in `/usr/local/xwiki/data`, exactly where the image
expects the permanent directory.

If the source instance was itself containerised, make sure the archive carries
no `hibernate.cfg.xml`, `xwiki.cfg` or `xwiki.properties` at the root of `data/`.
The image entry point copies those files over `WEB-INF` on every start, and a
stale `hibernate.cfg.xml` would point the new instance at the old database.

### 6. Let XWiki upgrade itself

Point the FQDN at the NS8 node, then start the instance:

```bash
systemctl --user start xwiki.service
```

The first start replays the XWiki schema migrations between the source version
and the version shipped by this module. On a wiki with a long history this takes
a while; do not interrupt it.

Then open `https://wiki.example.org` and log in as `superadmin`, with the
password chosen in step 2 (see [First login](#first-login)). XWiki
detects that the wiki content belongs to an older distribution and offers to
upgrade the flavor. Accept it and review the page conflicts it reports rather
than clicking through: pages customised on the source instance are the ones
that need a decision.

Once the wizard is done, go to **Administration → Extensions** and deal with any
extension still reported as invalid. Extensions that became part of XWiki
Standard since the source version, such as the CKEditor integration, are handled
by the wizard but are also where merge conflicts are most likely.

### Note on the context path

The Debian packages serve the wiki under `/xwiki`, while this module deploys it
in the `ROOT` context:

```
before:  https://old.example.org/xwiki/bin/view/Main/WebHome
after:   https://wiki.example.org/bin/view/Main/WebHome
```

Page references stored in the database are unaffected, but bookmarks, external
links and any absolute URL hardcoded in page content will break. Count them
before migrating:

```sql
SELECT COUNT(*) FROM xwikidoc WHERE XWD_CONTENT LIKE '%/xwiki/bin/%';
```

## Uninstall

```sh
remove-module --no-preserve xwiki1
```

This removes the wiki and its data. Take a backup first if you may need it.

## Troubleshooting

**The `superadmin` password is lost.** Set a new one in **Settings**. It is never shown back.

**The wiki shows no style or broken pages after a host name change.** XWiki builds its links
from the host name set in **Settings**. Save the right name there, the module restarts XWiki.

**XWiki is slow or stops with out-of-memory errors.** Raise the JVM heap size, see
[Memory](#memory).

### Look inside the instance

The commands run in the agent environment of the instance. To enter it:

```bash
runagent -m xwiki1
```

Check running containers:

```bash
podman ps
```

Example:

```
CONTAINER ID  IMAGE                                    COMMAND               CREATED        STATUS        NAMES
...           localhost/podman-pause:...               ...                   9 minutes ago  Up 9 minutes  xwiki-infra
...           docker.io/xwiki:18.10.0-mariadb-tomcat  catalina.sh run       9 minutes ago  Up 9 minutes  xwiki-app
...           docker.io/mariadb:11.4.14                --character-set-...   9 minutes ago  Up 9 minutes  mariadb-app
```

Inspect environment inside the XWiki container:

```bash
podman exec xwiki-app env
```

Open a shell:

```bash
podman exec -ti xwiki-app bash
```

XWiki logs:

```bash
podman logs -f xwiki-app
```
