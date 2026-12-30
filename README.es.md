# ns8-xwiki

[English](README.md) · [Français](README.fr.md) · **Español** · [Italiano](README.it.md) · [Deutsch](README.de.md)

Módulo de [XWiki](https://www.xwiki.org/) para [NethServer 8](https://github.com/NethServer/ns8-core).

Ejecuta XWiki (variante MariaDB/Tomcat) como un pod rootless de Podman junto a
MariaDB 11.4. El pod usa la red slirp4netns para que XWiki pueda llegar al proveedor de
cuentas LDAP de NS8 en el host sin reglas de cortafuegos adicionales.

## Patrocinador

La adaptación de XWiki a NethServer 8 ha sido financiada por
[Constance Associés](https://www.constance-associes.fr/). Damos las gracias a
Nicolas Braun, que patrocinó el trabajo y pidió que se publicara bajo la licencia
GPL-3.0-or-later en lugar de mantenerlo privado, para que cualquiera pueda ejecutarlo,
estudiarlo y mejorarlo.

## Arquitectura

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

| Contenedor | Imagen |
|-----------|-------|
| `xwiki-app` | variante MariaDB/Tomcat de `docker.io/xwiki` |
| `mariadb-app` | `docker.io/mariadb` |

Las etiquetas exactas están en [build-images.sh](build-images.sh). Consulte
[docs/architecture.md](docs/es/architecture.md) para la red, los archivos de configuración,
la contraseña de superadmin y la copia de seguridad.

## Documentación

- [Guía del administrador](docs/es/admin-guide.md): configurar el módulo, primer inicio de sesión,
  inicio de sesión con el dominio de usuarios, copia de seguridad y restauración, migración
  desde una instalación en servidor físico, resolución de problemas.
- [Arquitectura](docs/es/architecture.md): red, archivos de configuración, contraseña de
  superadmin, copia de seguridad, unidades y acciones.

## Instalación

```
add-module ghcr.io/stephdl/xwiki:latest 1
```

Ejemplo de salida:

```json
{"module_id":"xwiki1","image_name":"xwiki","image_url":"ghcr.io/stephdl/xwiki:latest"}
```

## Configuración

La instancia del módulo se llama `xwiki1`. Ejecute `configure-module`:

```bash
api-cli run configure-module --agent module/xwiki1 --data - <<EOF
{
  "host": "xwiki.domain.com",
  "lets_encrypt": false,
  "java_heap_mb": 1024
}
EOF
```

Parámetros:

| Parámetro | Tipo | Descripción |
|-----------|------|-------------|
| `host` | string | FQDN de XWiki (por ejemplo `xwiki.domain.com`) |
| `lets_encrypt` | bool | Solicitar un certificado de Let's Encrypt |
| `java_heap_mb` | int | Heap máximo de la JVM en MB (1024–8192, por defecto 1024) |
| `superadmin_password` | string | Contraseña nueva de la cuenta `superadmin`. Omítala para conservar la actual. Al menos 8 caracteres con minúsculas, mayúsculas, un número y un símbolo. Sin espacios al principio ni al final, sin caracteres de control |

El comando configura Traefik y reinicia XWiki con los nuevos ajustes.

Vuelva a leer la configuración con:

```bash
api-cli run get-configuration --agent module/xwiki1
```

Después, consulte [Primer inicio de sesión](docs/es/admin-guide.md#primer-inicio-de-sesión) en la guía del
administrador.

## Pruebas

El ejecutor está en `ns8-github-actions`, compartido por todos los módulos. Instálelo una vez:

    curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
    install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin

Después, desde este directorio:

    run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/xwiki:latest

Añada `RUN_UI_TESTS=true` para ejecutar también los casos con la etiqueta `ui`, que capturan las
páginas del módulo de cluster-admin en `tests/outputs/browser/screenshot/`.

Las pruebas están en `tests/xwiki.robot` (Robot Framework). Se ejecutan en orden:
install → configure → verify → uninstall.

Las pruebas unitarias del script `generate-xwiki-cfg` están en `tests/unit/`. Solo necesitan
podman:

    tests/unit/run.sh

Se ejecutan con Python 3.11 y 3.13, las versiones del núcleo de NS8, y la CI las ejecuta antes
de construir la imagen.

## Traducciones

La interfaz está traducida al inglés, francés, italiano, alemán, español, portugués, portugués
de Brasil y euskera, en `ui/public/i18n/<lang>/translation.json`. Este README y las páginas de
`docs/` están traducidos al francés, español, italiano y alemán, en `README.<lang>.md` y
`docs/<lang>/`.
