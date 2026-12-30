# Architecture

[English](../architecture.md) · **Français** · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Le fonctionnement interne de ns8-xwiki. Pour l'installation et l'usage quotidien, voir le
[README](../../README.fr.md).

## Réseau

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

Le pod publie Tomcat uniquement sur `127.0.0.1:TCP_PORT`. Traefik est la seule voie d'entrée, et
`configure-module` crée sa route avec une redirection de HTTP vers HTTPS.

Le pod utilise slirp4netns avec `allow_host_loopback=true` et associe le nom d'hôte
`accountprovider` à `10.0.2.2`, l'hôte vu depuis le pod. XWiki peut atteindre le proxy LDAP NS8
d'un domaine utilisateur sur l'hôte sans aucune règle de pare-feu. Le module ne configure ni
LDAP ni SMTP : réglez-les dans l'administration de XWiki après l'installation.

XWiki et MariaDB partagent le réseau du pod. XWiki atteint donc la base de données sur
`127.0.0.1`.

## Composants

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

`create-module` écrit `passwords.env` avec trois mots de passe aléatoires, en mode 0600. Il copie
`sql/init.sql` dans `state/initdb.d`, pour que l'utilisateur de base de données `xwiki` puisse
créer les schémas des sous-wikis. Il extrait aussi de l'image XWiki les fichiers `xwiki.cfg` et
`xwiki.properties` par défaut dans le répertoire d'état. Le module modifie ensuite ces fichiers
sur place et ne les réécrit jamais entièrement. Les modifications faites à la main sont donc
conservées.

À chaque démarrage de `xwiki-app`, deux scripts mettent à jour ces fichiers :

- `generate-xwiki-properties` ajoute `extension.repositories` quand il est absent, pour que le
  gestionnaire d'extensions puisse atteindre le dépôt Maven de XWiki et le registre
  d'extensions.
- `generate-xwiki-cfg` définit `xwiki.home` à `https://TRAEFIK_HOST/`. Sans cela, les liens CSS
  et JavaScript pointent vers le serveur Tomcat interne et le navigateur ne peut pas les
  charger. Il écrit `xwiki.superadminpassword` à partir de `passwords.env`, échappé pour un
  fichier de propriétés Java, et garde `xwiki.cfg` en mode 0600. Il ajoute aussi la liste des
  plugins par défaut quand `xwiki.cfg` n'en contient aucune. Cela arrive uniquement quand
  `create-module` n'a pas pu extraire le fichier de l'image : il laisse alors un fichier vide,
  et rien ne l'extrait à nouveau plus tard.

### Unités systemd

Toutes les unités sont des unités utilisateur du module.

| Unité | Rôle |
| --- | --- |
| `xwiki.service` | le pod rootless, publie `127.0.0.1:TCP_PORT` |
| `mariadb-app.service` | MariaDB, attend qu'elle réponde à un ping avant le démarrage de XWiki |
| `xwiki-app.service` | Tomcat avec XWiki, génère d'abord les fichiers de configuration |

## Mot de passe superadmin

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

`superadmin` est le super-utilisateur intégré de XWiki, hors de la base de données. Le module ne
renvoie jamais le mot de passe. `get-configuration` indique seulement si un mot de passe a été
choisi, et la page Paramètres affiche une option pour le changer au lieu d'un champ vide.

Une instance créée avant ce réglage n'a pas de `SUPERADMIN_PASSWORD_SET`. Le script
`update-module.d/10superadmin_password` lui donne la valeur `True`, car cette instance fonctionne
déjà avec un mot de passe aléatoire valide. Une nouvelle instance reçoit `False` de
`create-module`. Le script ne la modifie donc pas.

## Sauvegarde et restauration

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

La sauvegarde contient `state/xwiki.sql`, `state/passwords.env`, `state/xwiki.cfg`,
`state/xwiki.properties` et le volume `xwiki-data`
([state-include.conf](../../imageroot/etc/state-include.conf)). Le volume `mysql-data` est exclu :
la base de données voyage sous forme d'export, réalisé avec `--single-transaction` pour que XWiki
continue de fonctionner.

`passwords.env` revient avec restic et ne passe jamais par Redis. `06copyenv` restaure uniquement
les variables non secrètes. `40restore_database` importe l'export dans `mysql-data` avec un
conteneur MariaDB temporaire, sans réseau, puis `50traefik` exécute `configure-module` avec le
nom d'hôte et la taille du tas enregistrés. Cet appel crée à nouveau la route et démarre les
services.

Un clonage ou un déplacement copie l'état et les volumes, puis appelle aussi `configure-module`.
Il reprend également `SUPERADMIN_PASSWORD_SET` de la source, car `create-module` l'a déjà mis à
`False` dans la copie.

Tous passent `lets_encrypt: false` : l'enregistrement DNS ne pointe peut-être pas encore vers le
nœud, et un certificat refusé ferait échouer toute la tâche. Une copie conserve le nom d'hôte de
sa source, et une instance jamais configurée le reste.

## Actions

| Action | Rôle |
| --- | --- |
| `create-module` | génère les mots de passe, copie `init.sql`, extrait `xwiki.cfg` et `xwiki.properties` de l'image |
| `configure-module` | valide le nom d'hôte et le mot de passe, définit la route Traefik, écrit les paramètres, redémarre les services |
| `get-configuration` | nom d'hôte, Let's Encrypt, taille du tas et `superadmin_password_set`, jamais un mot de passe |
| `restore-module` | restaure les variables et la base de données, puis exécute `configure-module` sans Let's Encrypt |
| `clone-module` | exécute `configure-module` avec le nom d'hôte et la taille du tas de la source, sans Let's Encrypt |
| `destroy-module` | simple emplacement réservé, voir NethServer/dev#7058 |

`update-module.d` contient deux scripts : `10superadmin_password`, décrit ci-dessus, et
`20restart`, qui redémarre les services déjà en cours d'exécution.
