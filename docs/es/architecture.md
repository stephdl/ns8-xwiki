# Arquitectura

[English](../architecture.md) · [Français](../fr/architecture.md) · **Español** · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Cómo funciona ns8-xwiki por dentro. Para la instalación y el uso diario, consulte el
[README](../../README.es.md).

## Red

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

El pod publica Tomcat solo en `127.0.0.1:TCP_PORT`. Traefik es la única vía de entrada, y
`configure-module` crea su ruta con una redirección de HTTP a HTTPS.

El pod usa slirp4netns con `allow_host_loopback=true` y asocia el nombre de host
`accountprovider` a `10.0.2.2`, el host visto desde el pod. XWiki puede llegar al proxy LDAP
de NS8 de un dominio de usuarios en el host sin ninguna regla de cortafuegos. El módulo no
configura LDAP ni SMTP: defínalos en la administración de XWiki después de la instalación.

XWiki y MariaDB comparten la red del pod, así que XWiki llega a la base de datos en
`127.0.0.1`.

## Componentes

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

`create-module` escribe `passwords.env` con tres contraseñas aleatorias, modo 0600. Copia
`sql/init.sql` en `state/initdb.d`, para que el usuario `xwiki` de la base de datos pueda crear
los esquemas de los subwikis. También extrae los `xwiki.cfg` y `xwiki.properties` por defecto
de la imagen de XWiki al directorio de estado. Después, el módulo edita estos archivos en su sitio y nunca los
reescribe desde cero, así que los cambios hechos a mano se conservan.

En cada arranque de `xwiki-app`, dos scripts actualizan estos archivos:

- `generate-xwiki-properties` añade `extension.repositories` cuando falta, para que el Gestor
  de Extensiones pueda llegar al repositorio Maven de XWiki y al registro de extensiones.
- `generate-xwiki-cfg` fija `xwiki.home` en `https://TRAEFIK_HOST/`. Sin ello, los enlaces CSS
  y JavaScript apuntan al backend de Tomcat y el navegador no puede cargarlos. Escribe
  `xwiki.superadminpassword` a partir de `passwords.env`, escapado para un archivo de
  propiedades de Java, y mantiene `xwiki.cfg` en modo 0600. También añade la lista de plugins
  por defecto cuando `xwiki.cfg` no tiene ninguna. Eso solo ocurre cuando `create-module` no
  pudo extraer el archivo de la imagen: entonces deja un archivo vacío, y nada vuelve a
  extraerlo más tarde.

### Unidades de systemd

Todas las unidades son unidades de usuario del módulo.

| Unidad | Función |
| --- | --- |
| `xwiki.service` | el pod rootless, publica `127.0.0.1:TCP_PORT` |
| `mariadb-app.service` | MariaDB; la unidad espera a que responda a un ping antes de que arranque XWiki |
| `xwiki-app.service` | Tomcat con XWiki, genera antes los archivos de configuración |

## Contraseña de superadmin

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

`superadmin` es el superusuario integrado de XWiki, fuera de la base de datos. El módulo nunca
devuelve la contraseña. `get-configuration` solo indica si se eligió una, y Ajustes muestra un
interruptor para cambiarla en lugar de un campo vacío.

Una instancia creada antes de que existiera este ajuste no tiene `SUPERADMIN_PASSWORD_SET`. El
hook `update-module.d/10superadmin_password` lo pone a `True` en ese caso, porque esa instancia
ya funciona con una contraseña aleatoria válida. Una instancia nueva recibe `False` de
`create-module`, así que el hook no la toca.

## Copia de seguridad y restauración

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

La copia de seguridad contiene `state/xwiki.sql`, `state/passwords.env`, `state/xwiki.cfg`,
`state/xwiki.properties` y el volumen `xwiki-data`
([state-include.conf](../../imageroot/etc/state-include.conf)). El volumen `mysql-data` queda
fuera: la base de datos viaja como un volcado, hecho con `--single-transaction` para que XWiki
siga en marcha.

`passwords.env` vuelve con restic y nunca pasa por Redis. `06copyenv` solo restaura las
variables que no son secretas. `40restore_database` importa el volcado en `mysql-data` con un
contenedor MariaDB temporal, sin red, y después `50traefik` ejecuta `configure-module` con el
host y el tamaño de heap guardados. Esa llamada vuelve a crear la ruta y arranca los
servicios.

Una clonación o un traslado copia el estado y los volúmenes y después llama también a
`configure-module`. Además toma `SUPERADMIN_PASSWORD_SET` del origen, porque `create-module` ya
lo puso a `False` en la copia.

Todos pasan `lets_encrypt: false`: puede que el registro DNS todavía no apunte al nodo, y un
certificado rechazado haría fallar toda la tarea. Una copia conserva el nombre de host de su
origen, y una instancia que nunca se configuró sigue así.

## Acciones

| Acción | Finalidad |
| --- | --- |
| `create-module` | generar las contraseñas, copiar `init.sql`, extraer `xwiki.cfg` y `xwiki.properties` de la imagen |
| `configure-module` | validar el host y la contraseña, definir la ruta de Traefik, escribir los ajustes, reiniciar los servicios |
| `get-configuration` | host, Let's Encrypt, tamaño de heap y `superadmin_password_set`, nunca una contraseña |
| `restore-module` | restaurar las variables y la base de datos, y después ejecutar `configure-module` sin Let's Encrypt |
| `clone-module` | ejecutar `configure-module` con el host y el tamaño de heap del origen, sin Let's Encrypt |
| `destroy-module` | solo un marcador de posición, véase NethServer/dev#7058 |

`update-module.d` contiene dos hooks: `10superadmin_password`, descrito más arriba, y
`20restart`, que reinicia los servicios que ya están en marcha.
