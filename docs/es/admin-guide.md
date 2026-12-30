# Guía del administrador

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · **Español** · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Esta guía es para el administrador de NS8 que instala y gestiona el módulo. El funcionamiento
interno del módulo se explica en [arquitectura](architecture.md). Para el uso diario del wiki,
consulte la [documentación de XWiki](https://www.xwiki.org/xwiki/bin/view/Documentation/) (en
inglés).

Los ejemplos usan la instancia `xwiki1`.

## Instalación

```sh
add-module ghcr.io/stephdl/xwiki:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `xwiki1`.

## Páginas del módulo

**Estado** muestra los servicios, las imágenes y los volúmenes de la instancia, y el nodo en el
que se ejecuta. Un servicio detenido o con errores aparece ahí. **Reiniciar la aplicación**
reinicia la instancia. El wiki no está disponible durante unos instantes.

**Ajustes** contiene el nombre de host, el certificado de Let's Encrypt, la contraseña de
`superadmin` y la memoria de XWiki. **Guardar** permanece en la parte inferior de la pantalla e
indica los campos rechazados.

**Acerca de** muestra la versión del módulo y la versión de XWiki que ejecuta.

## Primera configuración

En **Ajustes**, indique el nombre de host del wiki, por ejemplo `wiki.example.org`. Su registro
DNS debe apuntar al nodo. Active **Solicitar certificado LE** solo cuando el nombre sea
accesible desde Internet en el puerto 80.

Elija la contraseña de `superadmin` en la misma página. La necesita para el primer inicio de
sesión.

Guarde. El módulo crea la ruta en Traefik y reinicia XWiki. Lo mismo se puede hacer desde la
línea de comandos, véase [Configuración](../../README.es.md#configuración) en el README.

### Memoria

El **Tamaño del heap de la JVM** define la memoria de XWiki, de 1024 a 8192 MB, 1024 por
defecto. Auméntelo cuando XWiki vaya lento o sus registros muestren errores de falta de
memoria. Deje espacio para MariaDB y para los demás módulos del nodo.

## Primer inicio de sesión

Una instancia nueva está vacía. En la primera visita, XWiki abre el Asistente de distribución,
que instala la variedad ("flavor") XWiki Standard. Inicie sesión como `superadmin` para
ejecutarlo.

`superadmin` es el superusuario integrado de XWiki. No se guarda en la base de datos. Elija su
contraseña en la página Ajustes, o con el parámetro `superadmin_password` de
`configure-module`. El módulo la conserva en `state/passwords.env` y la escribe en `xwiki.cfg`
en cada arranque. Nunca se vuelve a mostrar: si se pierde, defina una nueva desde Ajustes.

Hasta que se elija una contraseña, `superadmin` conserva la contraseña aleatoria generada en la
instalación. Una instancia actualizada desde la 1.1.4 o anterior también conserva su
contraseña aleatoria, y Ajustes solo ofrece cambiarla. Léala en el nodo si la necesita:

```bash
runagent -m xwiki1 grep XWIKI_SUPERADMIN_PASSWORD passwords.env
```

Mientras la variedad no esté instalada, los miembros de `XWikiAdminGroup` no tienen derechos de
administración: es la variedad la que los concede. Cuando termine el asistente, cree su propia
cuenta de administrador y use `superadmin` solo para recuperación.

## Inicio de sesión con el dominio de usuarios

El módulo no conecta XWiki con un dominio de usuarios. Hágalo a mano en la administración de
XWiki, después de instalar la variedad, con la extensión
[LDAP Authenticator](https://extensions.xwiki.org/xwiki/bin/view/Extension/LDAP/Authenticator/).
Desde XWiki, el proxy LDAP de NS8 del nodo responde en el nombre de host `accountprovider`.

Tenga a mano la contraseña de `superadmin` mientras lo hace. Un ajuste LDAP incorrecto puede
dejar fuera a todos los usuarios del dominio, y `superadmin` sigue funcionando porque no pasa
por LDAP.

## Copia de seguridad, restauración y clonación

La copia de seguridad NS8 del módulo contiene la base de datos, en forma de volcado hecho mientras
XWiki está en marcha, el volumen `xwiki-data` con los adjuntos y las extensiones, y los
archivos de configuración.

Una restauración lo devuelve todo, con el mismo nombre de host y la misma memoria. La contraseña
de `superadmin` también vuelve. Una clonación o un traslado copia la instancia con los mismos
ajustes, nombre de host incluido.

Let's Encrypt siempre queda desactivado tras una restauración, una clonación o un traslado,
porque puede que el registro DNS todavía no apunte al nodo. Actívelo de nuevo en **Ajustes**
cuando ya apunte.

Un clon, o una restauración junto al original, responde en el mismo nombre de host que su
origen. Cambie el nombre de host de uno de ellos, o elimine el que no necesite.

## Migrar desde una instalación en servidor físico

Estos pasos migran una instancia de XWiki existente, instalada con los paquetes de
Debian/Ubuntu (`xwiki-tomcat9-mysql` y compañía), a este módulo. El módulo ejecuta una versión
de XWiki más reciente que la mayoría de las instancias en servidor físico, así que la migración
consiste en mover los datos y dejar que el propio XWiki haga después la actualización sobre
ellos.

El procedimiento supone que la instancia de origen guarda los adjuntos en el sistema de
archivos, que es lo predeterminado (`xwiki.store.attachment.hint=file`). Confirme la ubicación
del directorio permanente antes de empezar:

```bash
grep -i permanentDirectory /etc/xwiki/xwiki.properties
```

XWiki no debe arrancarse primero contra una base de datos vacía: se instala el módulo, se
sustituyen ambos volúmenes por los datos de origen, y solo entonces se accede a la instancia
por HTTP para que el Asistente de distribución pueda actualizarla.

### 1. Exportar la instancia de origen

Ejecute esto en el servidor antiguo. El volcado de la base de datos se puede hacer mientras el
wiki sigue atendiendo peticiones. Vuelque primero la base de datos y empaquete los archivos
inmediatamente después, para que cualquier adjunto subido entretanto acabe como un archivo
huérfano inofensivo y no como un adjunto roto.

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

El volcado **debe** llamarse `xwiki.sql`: es el nombre de archivo que espera la acción de
restauración usada en el paso 4.

`--no-tablespaces` y `--set-gtid-purged=OFF` son opciones exclusivas de MySQL. Quítelas si el
origen usa MariaDB. `--owner=0 --group=0 --numeric-owner` es importante: los archivos de origen
pertenecen al usuario `tomcat`, y conservar esos ID numéricos produciría un directorio
permanente en el que el contenedor rootless no puede escribir.

XWiki reconstruye los directorios excluidos en el siguiente arranque. Dejar fuera el índice
Solr es intencionado: se reconstruye desde cero con la versión nueva. Excluirlos también evita
que `tar` falle con los archivos que la instancia en marcha está escribiendo.

Comprobaciones antes de transferir los archivos:

```bash
tail -1 xwiki.sql                                   # "-- Dump completed"
grep -c '_0900_' xwiki.sql                          # must be 0
tar tzf xwiki-data.tar.gz | grep -c 'data/store/file/'
tar tzf xwiki-data.tar.gz | grep -c 'data/extension/'
```

Un recuento de `_0900_` distinto de cero significa que el origen usa una intercalación de
MySQL 8 que MariaDB no conoce. XWiki exige de todos modos una intercalación binaria, así que
reescriba esas apariciones como `utf8mb4_bin` antes de importar:

```bash
sed -i 's/utf8mb4_0900_ai_ci/utf8mb4_bin/g; s/utf8mb4_0900_as_cs/utf8mb4_bin/g' xwiki.sql
```

Copie `xwiki.sql` y `xwiki-data.tar.gz` al nodo NS8.

### 2. Instalar y configurar el módulo

Use el FQDN en el que se servirá el wiki:

```bash
add-module ghcr.io/stephdl/xwiki:latest 1

api-cli run configure-module --agent module/xwiki1 --data - <<'EOF'
{"host":"wiki.example.org","lets_encrypt":true,"java_heap_mb":3072,"superadmin_password":"Choose,Your0wn"}
EOF
```

Elija una contraseña real para `superadmin_password`: es la cuenta que se usa en el paso 6.

Dé algo de margen a la JVM: las migraciones de esquema y la reindexación completa de Solr que
vienen después son los momentos de mayor consumo de memoria en la vida de la instancia. El
valor se puede volver a reducir con una segunda llamada a `configure-module` cuando termine la
migración.

### 3. Detener la instancia y borrar ambos volúmenes

```bash
runagent -m xwiki1
systemctl --user stop xwiki.service
podman volume rm mysql-data xwiki-data
```

Los dos volúmenes deben sustituirse a la vez. La base de datos registra qué extensiones están
instaladas, y `extension/repository` dentro del directorio permanente contiene sus artefactos:
mezclar el estado recién instalado con los datos de origen deja extensiones referenciadas en un
lado y ausentes en el otro, lo que hace que el Asistente de distribución falle de formas
difíciles de entender.

Eliminar `mysql-data` es además lo que permite que funcione el paso siguiente: el punto de
entrada de MariaDB solo ejecuta los scripts de `docker-entrypoint-initdb.d` cuando inicializa
un directorio de datos vacío.

### 4. Restaurar la base de datos


`xwiki.sql` debe estar en el directorio `$AGENT_STATE_DIR`:

```bash
runagent -m xwiki1
cp /path/to/xwiki.sql .
../actions/restore-module/40restore_database
```

La acción mueve `xwiki.sql` a `initdb.d/`, arranca un contenedor MariaDB temporal sobre el
volumen `mysql-data`, reproduce el volcado y se apaga limpiamente. Como los archivos se cargan
en orden alfabético, el `init.sql` del propio módulo se ejecuta antes que el volcado y su
`GRANT` global sobrevive al `DROP DATABASE` que contiene el volcado. XWiki necesita el
privilegio `PROCESS`, que un permiso limitado a un esquema no daría.

### 5. Restaurar el directorio permanente

```bash
podman volume create xwiki-data
podman volume import xwiki-data /path/to/xwiki-data.tar.gz
```

El volumen se monta en `/usr/local/xwiki`, y el archivo contiene `data/` en su raíz, así que
los archivos quedan en `/usr/local/xwiki/data`, justo donde la imagen espera el directorio
permanente.

Si la instancia de origen también estaba en un contenedor, asegúrese de que el archivo no lleve
`hibernate.cfg.xml`, `xwiki.cfg` ni `xwiki.properties` en la raíz de `data/`. El punto de
entrada de la imagen copia esos archivos sobre `WEB-INF` en cada arranque, y un
`hibernate.cfg.xml` obsoleto apuntaría la instancia nueva a la base de datos antigua.

### 6. Dejar que XWiki se actualice

Apunte el FQDN al nodo NS8 y después arranque la instancia:

```bash
systemctl --user start xwiki.service
```

El primer arranque reproduce las migraciones de esquema de XWiki entre la versión de origen y
la versión que incluye este módulo. En un wiki con una larga historia esto lleva un rato. No lo
interrumpa.

Después abra `https://wiki.example.org` e inicie sesión como `superadmin`, con la contraseña
elegida en el paso 2 (véase [Primer inicio de sesión](#primer-inicio-de-sesión)). XWiki detecta que el
contenido del wiki pertenece a una distribución más antigua y ofrece actualizar la variedad.
Acepte la actualización y revise los conflictos de páginas que señala, sin aceptar todo a ciegas: las
páginas personalizadas en la instancia de origen son las que requieren una decisión.

Cuando termine el asistente, vaya a **Administración → Gestor de Extensiones** y resuelva las
extensiones que sigan apareciendo como no válidas. Las extensiones que han pasado a formar
parte de XWiki Standard desde la versión de origen, como la integración de CKEditor, las
gestiona el asistente, pero son también donde es más probable que haya conflictos de fusión.

### Nota sobre la ruta de contexto

Los paquetes de Debian sirven el wiki bajo `/xwiki`, mientras que este módulo lo despliega en
el contexto `ROOT`:

```
before:  https://old.example.org/xwiki/bin/view/Main/WebHome
after:   https://wiki.example.org/bin/view/Main/WebHome
```

Las referencias a páginas guardadas en la base de datos no se ven afectadas, pero los
marcadores, los enlaces externos y cualquier URL absoluta escrita en el contenido de las
páginas dejarán de funcionar. Cuéntelos antes de migrar:

```sql
SELECT COUNT(*) FROM xwikidoc WHERE XWD_CONTENT LIKE '%/xwiki/bin/%';
```

## Desinstalación

```sh
remove-module --no-preserve xwiki1
```

Esto elimina el wiki y sus datos. Haga antes una copia de seguridad si puede necesitarlos.

## Resolución de problemas

**Se ha perdido la contraseña de `superadmin`.** Defina una nueva en **Ajustes**. Nunca se
vuelve a mostrar.

**El wiki no muestra estilos o tiene páginas rotas tras cambiar el nombre de host.** XWiki
construye sus enlaces a partir del nombre de host definido en **Ajustes**. Guarde ahí el nombre
correcto y el módulo reiniciará XWiki.

**XWiki va lento o se detiene con errores de falta de memoria.** Aumente el tamaño del heap de
la JVM, véase [Memoria](#memoria).

### Mirar dentro de la instancia

Los comandos se ejecutan en el entorno del agente de la instancia. Para entrar en él:

```bash
runagent -m xwiki1
```

Compruebe los contenedores en ejecución:

```bash
podman ps
```

Ejemplo:

```
CONTAINER ID  IMAGE                                    COMMAND               CREATED        STATUS        NAMES
...           localhost/podman-pause:...               ...                   9 minutes ago  Up 9 minutes  xwiki-infra
...           docker.io/xwiki:18.10.0-mariadb-tomcat  catalina.sh run       9 minutes ago  Up 9 minutes  xwiki-app
...           docker.io/mariadb:11.4.14                --character-set-...   9 minutes ago  Up 9 minutes  mariadb-app
```

Inspeccione el entorno dentro del contenedor de XWiki:

```bash
podman exec xwiki-app env
```

Abra un shell:

```bash
podman exec -ti xwiki-app bash
```

Registros de XWiki:

```bash
podman logs -f xwiki-app
```
