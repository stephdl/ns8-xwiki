# Guide de l'administrateur

[English](../admin-guide.md) · **Français** · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Ce guide s'adresse à l'administrateur NS8 qui installe et exploite le module. Le fonctionnement
interne du module est décrit dans [architecture](architecture.md). Pour l'usage quotidien du wiki
lui-même, voir la [documentation XWiki](https://www.xwiki.org/xwiki/bin/view/Documentation/).

Les exemples utilisent l'instance `xwiki1`.

## Installation

```sh
add-module ghcr.io/stephdl/xwiki:latest 1
```

La sortie de la commande renvoie le nom de l'instance, par exemple `xwiki1`.

## Pages du module

**État** affiche les services, les images et les volumes de l'instance, ainsi que le nœud sur
lequel elle fonctionne. Un service arrêté ou en échec y apparaît. **Redémarrer l'application**
redémarre l'instance. Le wiki est indisponible pendant un court moment.

**Paramètres** contient le nom d'hôte, le certificat Let's Encrypt, le mot de passe `superadmin`
et la mémoire de XWiki. **Enregistrer** reste en bas de l'écran et indique les champs refusés.

**À propos** affiche la version du module et la version de XWiki qu'il exécute.

## Première configuration

Dans **Paramètres**, définissez le nom d'hôte du wiki, par exemple `wiki.example.org`. Son
enregistrement DNS doit pointer vers le nœud. Activez **Let's Encrypt** uniquement quand ce nom
est joignable depuis Internet sur le port 80.

Choisissez le mot de passe `superadmin` dans la même page. Vous en avez besoin pour la première
connexion.

Enregistrez. Le module crée la route dans Traefik et redémarre XWiki. La même opération est
possible en ligne de commande, voir [Configuration](../../README.fr.md#configuration) dans le README.

### Mémoire

La **Taille du tas JVM** définit la mémoire de XWiki, de 1024 à 8192 Mo, 1024 par défaut.
Augmentez-la quand XWiki est lent ou quand ses journaux montrent des erreurs de mémoire
insuffisante. Laissez de la place à MariaDB et aux autres modules du nœud.

## Première connexion

Une nouvelle instance est vide. À la première visite, XWiki ouvre l'Assistant de Distribution,
qui installe la flavor XWiki Standard. Connectez-vous en tant que `superadmin` pour l'exécuter.

`superadmin` est le super-utilisateur intégré de XWiki. Il n'est pas stocké dans la base de
données. Choisissez son mot de passe dans la page Paramètres, ou avec le paramètre
`superadmin_password` de `configure-module`. Le module le conserve dans `state/passwords.env` et
l'écrit dans `xwiki.cfg` à chaque démarrage. Il n'est jamais réaffiché : s'il est perdu,
définissez-en un nouveau depuis les paramètres.

Tant qu'aucun mot de passe n'est choisi, `superadmin` garde le mot de passe aléatoire généré à
l'installation. Une instance mise à jour depuis la version 1.1.4 ou une version antérieure
conserve aussi son mot de passe aléatoire, et la page Paramètres propose seulement de le changer.
Lisez-le sur le nœud si nécessaire :

```bash
runagent -m xwiki1 grep XWIKI_SUPERADMIN_PASSWORD passwords.env
```

Tant que la flavor n'est pas installée, les membres de `XWikiAdminGroup` n'ont aucun droit
d'administration : c'est la flavor qui les accorde. Une fois l'assistant terminé, créez votre
propre compte administrateur et réservez `superadmin` à la récupération.

## Connexion avec un domaine utilisateur

Le module ne connecte pas XWiki à un domaine utilisateur. Faites-le à la main dans
l'administration de XWiki, après l'installation de la flavor, avec l'extension
[LDAP Authenticator](https://extensions.xwiki.org/xwiki/bin/view/Extension/LDAP/Authenticator/).
Depuis XWiki, le proxy LDAP NS8 du nœud répond sur le nom d'hôte `accountprovider`.

Gardez le mot de passe `superadmin` à portée de main pendant cette opération. Un mauvais réglage
LDAP peut bloquer tous les utilisateurs du domaine, et `superadmin` fonctionne toujours, car il
ne passe pas par LDAP.

## Sauvegarde, restauration et clonage

La sauvegarde NS8 du module contient la base de données, sous forme d'un export réalisé pendant
que XWiki fonctionne, le volume `xwiki-data` avec les pièces jointes et les extensions, et les
fichiers de configuration.

Une restauration les rétablit tous, avec le même nom d'hôte et la même mémoire. Le mot de passe
`superadmin` revient aussi. Un clonage ou un déplacement copie l'instance avec les mêmes
paramètres, nom d'hôte compris.

Let's Encrypt est toujours désactivé après une restauration, un clonage ou un déplacement, car
l'enregistrement DNS ne pointe peut-être pas encore vers le nœud. Activez-le à nouveau dans
**Paramètres** quand c'est le cas.

Un clone, ou une restauration à côté de l'original, répond sur le même nom d'hôte que sa source.
Changez le nom d'hôte de l'une des deux instances, ou supprimez celle dont vous n'avez pas
besoin.

## Migrer depuis une installation bare metal

Ces étapes migrent vers ce module une instance XWiki existante, installée à partir des paquets
Debian/Ubuntu (`xwiki-tomcat9-mysql` et associés). Le module exécute une version de XWiki plus
récente que la plupart des instances bare metal. La migration consiste donc à déplacer les
données, puis XWiki effectue lui-même la mise à niveau sur place.

La procédure suppose que l'instance source stocke les pièces jointes sur le système de fichiers,
ce qui est le cas par défaut (`xwiki.store.attachment.hint=file`). Confirmez l'emplacement du
répertoire permanent avant de commencer :

```bash
grep -i permanentDirectory /etc/xwiki/xwiki.properties
```

XWiki ne doit pas d'abord être démarré sur une base de données vide : on installe le module, on
remplace les deux volumes par les données source, et c'est seulement ensuite qu'on accède à
l'instance en HTTP, pour que l'Assistant de Distribution puisse la mettre à niveau.

### 1. Exporter l'instance source

Exécutez cette étape sur l'ancien serveur. L'export de la base de données peut être réalisé
pendant que le wiki répond encore aux requêtes. Exportez d'abord la base, puis archivez les
fichiers immédiatement après. Ainsi, une pièce jointe envoyée entre les deux devient un simple
fichier orphelin sans conséquence, et non une pièce jointe cassée.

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

L'export **doit** s'appeler `xwiki.sql` : c'est le nom de fichier attendu par l'action de
restauration utilisée à l'étape 4.

`--no-tablespaces` et `--set-gtid-purged=OFF` sont des options propres à MySQL. Retirez-les si la
source utilise MariaDB. `--owner=0 --group=0 --numeric-owner` est important : les fichiers source
appartiennent à l'utilisateur `tomcat`, et conserver ces identifiants numériques produirait un
répertoire permanent dans lequel le conteneur rootless ne peut pas écrire.

Les répertoires exclus sont reconstruits par XWiki au démarrage suivant. L'exclusion de l'index
Solr est volontaire : il est reconstruit entièrement pour la nouvelle version. Les exclusions
évitent aussi que `tar` échoue sur des fichiers que l'instance en production est en train
d'écrire.

Contrôles de cohérence avant de transférer les archives :

```bash
tail -1 xwiki.sql                                   # "-- Dump completed"
grep -c '_0900_' xwiki.sql                          # must be 0
tar tzf xwiki-data.tar.gz | grep -c 'data/store/file/'
tar tzf xwiki-data.tar.gz | grep -c 'data/extension/'
```

Un nombre de `_0900_` différent de zéro signifie que la source utilise une collation MySQL 8 que
MariaDB ne connaît pas. XWiki exige de toute façon une collation binaire. Remplacez donc ces
occurrences par `utf8mb4_bin` avant l'import :

```bash
sed -i 's/utf8mb4_0900_ai_ci/utf8mb4_bin/g; s/utf8mb4_0900_as_cs/utf8mb4_bin/g' xwiki.sql
```

Copiez `xwiki.sql` et `xwiki-data.tar.gz` sur le nœud NS8.

### 2. Installer et configurer le module

Utilisez le nom de domaine complet sur lequel le wiki sera servi :

```bash
add-module ghcr.io/stephdl/xwiki:latest 1

api-cli run configure-module --agent module/xwiki1 --data - <<'EOF'
{"host":"wiki.example.org","lets_encrypt":true,"java_heap_mb":3072,"superadmin_password":"Choose,Your0wn"}
EOF
```

Choisissez un vrai `superadmin_password` : c'est le compte utilisé à l'étape 6.

Laissez de la marge à la JVM : les migrations de schéma et la réindexation complète de Solr qui
suivent sont les moments les plus gourmands en mémoire de la vie de l'instance. Vous pourrez
réduire la valeur avec un second appel de `configure-module` une fois la migration terminée.

### 3. Arrêter l'instance et supprimer les deux volumes

```bash
runagent -m xwiki1
systemctl --user stop xwiki.service
podman volume rm mysql-data xwiki-data
```

Les deux volumes doivent être remplacés ensemble. La base de données enregistre les extensions
installées, et `extension/repository`, dans le répertoire permanent, contient leurs artefacts.
Mélanger l'état fraîchement installé avec les données source laisse des extensions référencées
d'un côté et absentes de l'autre, ce qui fait échouer l'Assistant de Distribution de façon
obscure.

La suppression de `mysql-data` est aussi ce qui permet à l'étape suivante de fonctionner : le
point d'entrée de MariaDB exécute les scripts de `docker-entrypoint-initdb.d` uniquement quand il
initialise un répertoire de données vide.

### 4. Restaurer la base de données


`xwiki.sql` doit se trouver dans le répertoire `$AGENT_STATE_DIR` :

```bash
runagent -m xwiki1
cp /path/to/xwiki.sql .
../actions/restore-module/40restore_database
```

L'action déplace `xwiki.sql` dans `initdb.d/`, démarre un conteneur MariaDB temporaire sur le
volume `mysql-data`, rejoue l'export et s'arrête proprement. Comme les fichiers sont exécutés par
ordre alphabétique, le fichier `init.sql` du module s'exécute avant l'export, et son `GRANT`
global survit au `DROP DATABASE` contenu dans l'export. XWiki a besoin du privilège `PROCESS`,
qu'un droit limité à un schéma ne fournirait pas.

### 5. Restaurer le répertoire permanent

```bash
podman volume create xwiki-data
podman volume import xwiki-data /path/to/xwiki-data.tar.gz
```

Le volume est monté sur `/usr/local/xwiki`, et l'archive contient `data/` à sa racine. Les
fichiers arrivent donc dans `/usr/local/xwiki/data`, exactement là où l'image attend le
répertoire permanent.

Si l'instance source était elle-même conteneurisée, vérifiez que l'archive ne contient aucun
`hibernate.cfg.xml`, `xwiki.cfg` ou `xwiki.properties` à la racine de `data/`. Le point d'entrée
de l'image copie ces fichiers par-dessus `WEB-INF` à chaque démarrage, et un `hibernate.cfg.xml`
périmé ferait pointer la nouvelle instance vers l'ancienne base de données.

### 6. Laisser XWiki se mettre à niveau

Faites pointer le nom de domaine complet vers le nœud NS8, puis démarrez l'instance :

```bash
systemctl --user start xwiki.service
```

Le premier démarrage rejoue les migrations de schéma de XWiki entre la version source et la
version livrée par ce module. Sur un wiki avec un long historique, cela prend un certain temps.
Ne l'interrompez pas.

Ouvrez ensuite `https://wiki.example.org` et connectez-vous en tant que `superadmin`, avec le mot
de passe choisi à l'étape 2 (voir [Première connexion](#première-connexion)). XWiki détecte que le
contenu du wiki appartient à une distribution plus ancienne et propose de mettre à niveau la
flavor. Acceptez, puis examinez les conflits de pages signalés au lieu de les valider sans les
lire. Les pages personnalisées sur l'instance source sont celles qui demandent une décision.

Une fois l'assistant terminé, allez dans **Administration → Extensions** et traitez toute
extension encore signalée comme invalide. Les extensions intégrées à XWiki Standard depuis la
version source, comme l'intégration de CKEditor, sont prises en charge par l'assistant, mais
c'est aussi là que les conflits de fusion sont les plus probables.

### Remarque sur le chemin de contexte

Les paquets Debian servent le wiki sous `/xwiki`, alors que ce module le déploie dans le contexte
`ROOT` :

```
before:  https://old.example.org/xwiki/bin/view/Main/WebHome
after:   https://wiki.example.org/bin/view/Main/WebHome
```

Les références de pages stockées dans la base de données ne sont pas affectées, mais les favoris,
les liens externes et toute URL absolue écrite en dur dans le contenu des pages seront cassés.
Comptez-les avant de migrer :

```sql
SELECT COUNT(*) FROM xwikidoc WHERE XWD_CONTENT LIKE '%/xwiki/bin/%';
```

## Désinstallation

```sh
remove-module --no-preserve xwiki1
```

Cette commande supprime le wiki et ses données. Faites d'abord une sauvegarde si vous risquez
d'en avoir besoin.

## Dépannage

**Le mot de passe `superadmin` est perdu.** Définissez-en un nouveau dans **Paramètres**. Il
n'est jamais réaffiché.

**Le wiki s'affiche sans style ou avec des pages cassées après un changement de nom d'hôte.**
XWiki construit ses liens à partir du nom d'hôte défini dans **Paramètres**. Enregistrez-y le bon
nom. Le module redémarre alors XWiki.

**XWiki est lent ou s'arrête avec des erreurs de mémoire insuffisante.** Augmentez la taille du
tas JVM, voir [Mémoire](#mémoire).

### Examiner l'instance

Les commandes s'exécutent dans l'environnement de l'agent de l'instance. Pour y entrer :

```bash
runagent -m xwiki1
```

Vérifiez les conteneurs en cours d'exécution :

```bash
podman ps
```

Exemple :

```
CONTAINER ID  IMAGE                                    COMMAND               CREATED        STATUS        NAMES
...           localhost/podman-pause:...               ...                   9 minutes ago  Up 9 minutes  xwiki-infra
...           docker.io/xwiki:18.10.0-mariadb-tomcat  catalina.sh run       9 minutes ago  Up 9 minutes  xwiki-app
...           docker.io/mariadb:11.4.14                --character-set-...   9 minutes ago  Up 9 minutes  mariadb-app
```

Inspectez l'environnement à l'intérieur du conteneur XWiki :

```bash
podman exec xwiki-app env
```

Ouvrez un shell :

```bash
podman exec -ti xwiki-app bash
```

Journaux de XWiki :

```bash
podman logs -f xwiki-app
```
