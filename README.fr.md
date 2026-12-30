# ns8-xwiki

[English](README.md) · **Français** · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Module [XWiki](https://www.xwiki.org/) pour [NethServer 8](https://github.com/NethServer/ns8-core).

Il exécute XWiki (variante MariaDB/Tomcat) dans un pod Podman rootless, avec MariaDB 11.4. Le
pod utilise le réseau slirp4netns. XWiki peut donc atteindre le fournisseur de comptes LDAP de
NS8 sur l'hôte sans aucune règle de pare-feu supplémentaire.

## Parrain

Le portage de XWiki sur NethServer 8 a été financé par
[Constance Associés](https://www.constance-associes.fr/). Nous remercions Nicolas Braun, qui a
parrainé ce travail et a demandé qu'il soit publié sous la licence GPL-3.0-or-later plutôt que
gardé privé, afin que chacun puisse l'exécuter, l'étudier et l'améliorer.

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

| Conteneur | Image |
|-----------|-------|
| `xwiki-app` | `docker.io/xwiki` variante MariaDB/Tomcat |
| `mariadb-app` | `docker.io/mariadb` |

Les tags exacts sont dans [build-images.sh](build-images.sh). Voir
[docs/architecture.md](docs/fr/architecture.md) pour le réseau, les fichiers de configuration, le
mot de passe superadmin et la sauvegarde.

## Documentation

- [Guide de l'administrateur](docs/fr/admin-guide.md) : configurer le module, première connexion,
  connexion avec un domaine utilisateur, sauvegarde et restauration, migration depuis une
  installation bare metal, dépannage.
- [Architecture](docs/fr/architecture.md) : réseau, fichiers de configuration, mot de passe
  superadmin, sauvegarde, unités et actions.

## Installation

```
add-module ghcr.io/stephdl/xwiki:latest 1
```

Exemple de sortie :

```json
{"module_id":"xwiki1","image_name":"xwiki","image_url":"ghcr.io/stephdl/xwiki:latest"}
```

## Configuration

L'instance du module s'appelle `xwiki1`. Lancez `configure-module` :

```bash
api-cli run configure-module --agent module/xwiki1 --data - <<EOF
{
  "host": "xwiki.domain.com",
  "lets_encrypt": false,
  "java_heap_mb": 1024
}
EOF
```

Paramètres :

| Paramètre | Type | Description |
|-----------|------|-------------|
| `host` | string | Nom de domaine complet de XWiki (par exemple `xwiki.domain.com`) |
| `lets_encrypt` | bool | Demander un certificat Let's Encrypt |
| `java_heap_mb` | int | Tas maximal de la JVM en Mo (1024–8192, 1024 par défaut) |
| `superadmin_password` | string | Nouveau mot de passe du compte `superadmin`. Omettez-le pour conserver le mot de passe actuel. Au moins 8 caractères avec des minuscules, des majuscules, un chiffre et un symbole. Pas d'espace au début ni à la fin, pas de caractère de contrôle |

La commande configure Traefik et redémarre XWiki avec les nouveaux paramètres.

Relisez la configuration avec :

```bash
api-cli run get-configuration --agent module/xwiki1
```

Ensuite, voir [Première connexion](docs/fr/admin-guide.md#première-connexion) dans le guide de
l'administrateur.

## Tests

Le lanceur se trouve dans `ns8-github-actions`, partagé par tous les modules. Installez-le une
seule fois :

    curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
    install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin

Puis, depuis ce répertoire :

    run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/xwiki:latest

Ajoutez `RUN_UI_TESTS=true` pour exécuter aussi les cas marqués `ui`, qui capturent les pages du
module dans cluster-admin vers `tests/outputs/browser/screenshot/`.

Les tests sont dans `tests/xwiki.robot` (Robot Framework). Ils s'exécutent dans cet ordre :
installation → configuration → vérification → désinstallation.

Les tests unitaires du script `generate-xwiki-cfg` sont dans `tests/unit/`. Ils n'ont besoin que
de podman :

    tests/unit/run.sh

Ils s'exécutent sur Python 3.11 et 3.13, les versions du core NS8, et la CI les exécute avant la
construction de l'image.

## Traductions

L'interface est traduite en anglais, français, italien, allemand, espagnol, portugais, portugais
du Brésil et basque, dans `ui/public/i18n/<lang>/translation.json`. Ce README et les pages de
`docs/` sont traduits en français, espagnol, italien et allemand, dans `README.<lang>.md` et
`docs/<lang>/`.
