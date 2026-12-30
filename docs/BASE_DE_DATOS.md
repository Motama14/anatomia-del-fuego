# Base de datos del histórico

Usa una base local por persona para desarrollar. La base compartida de RDS solo recibe migraciones de `main` y lotes revisados. La ejecución local del visor HTML no necesita PostgreSQL. Las instrucciones usan PowerShell desde la raíz, Java 17, Maven 3.9, los clientes de PostgreSQL 17 y el entorno de [Python del proyecto](HISTORICO.md).

## Arranque local

1. Si no existe `.env`, copia [la plantilla](../.env.example) en `.env`. Pon una contraseña local exclusiva. Mantén el nombre de la base y del usuario en `fuego`. Usa un puerto local libre.
2. Docker Compose lee `.env`. Para que Python y Spring Boot reciban las mismas variables, cárgalas en **cada** consola local. Este ejemplo espera valores literales sin comillas, uno por línea. No uses aquí parámetros de RDS.

```powershell
if (!(Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
# Completa POSTGRES_PASSWORD en el archivo local antes de continuar.
foreach ($linea in Get-Content -LiteralPath .env) {
    if ($linea -match '^(POSTGRES_(?:HOST|PORT|DB|USER|PASSWORD))=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
if ($env:POSTGRES_HOST -ne 'localhost' -or !$env:POSTGRES_PASSWORD) { throw 'Revisa .env local' }
docker compose config -q
docker compose up -d --wait db
docker compose ps
mvn -B -f backend/pom.xml package
java -jar backend/target/backend-0.1.0.jar --spring.main.web-application-type=none
```

[Compose](../docker-compose.yml) usa [PostGIS 17-3.5](https://github.com/postgis/docker-postgis) con PostgreSQL 17, volumen persistente y comprobación con `pg_isready`. La conexión entrante está limitada al propio equipo. El mantenedor ha dejado de actualizar esta etiqueta. Antes de cambiarla, verifica una restauración en otra base. Para pausar el servicio local usa `docker compose stop db`. Conserva el volumen. Cambiar una contraseña en la plantilla no modifica una base ya inicializada.

### Pruebas con PostGIS

Las pruebas de integración solo se activan con `POSTGRES_DB=fuego_pruebas` y fuerzan la URL a localhost. Utilizan filas sintéticas dentro de transacciones. La [CI](../.github/workflows/ci.yml) crea esta base en un contenedor de cada ejecución. Para reproducirlo, abre una consola aparte sin credenciales de RDS y elige un puerto libre.

```powershell
$env:POSTGRES_DB='fuego_pruebas'
$env:POSTGRES_USER='fuego'
$env:POSTGRES_PORT='55432'
$env:POSTGRES_PASSWORD=[guid]::NewGuid().ToString('N')
docker compose -p fuego-pruebas up -d --wait db
mvn -B -f backend/pom.xml verify
docker compose -p fuego-pruebas stop db
```

Conserva la contraseña de esa base en un gestor local para las siguientes ejecuciones sobre el mismo volumen. Las pruebas ordinarias de controlador también funcionan sin Docker.

## RDS y permisos

La creación de la instancia, el bucket y las reglas de entrada se hace fuera del proyecto. No se incluyen direcciones de servidor ni certificados en Git. La persona responsable debe autorizar el equipo para PostgreSQL y suministrar el nombre DNS de la instancia en `POSTGRES_HOST`. Usa una consola independiente con `POSTGRES_DB=fuego`, puerto 5432, `POSTGRES_USER=fuego` y `POSTGRES_PASSWORD` inyectada por el gestor de secretos. No imprimas el entorno.

Descarga el [paquete de confianza de Amazon RDS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html) fuera de Git. Sigue las instrucciones de [conexión TLS para PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html).

```powershell
New-Item -ItemType Directory -Force .local | Out-Null
Invoke-WebRequest -Uri 'https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem' -OutFile .local/global-bundle.pem
$env:PGSSLMODE='verify-full'
$env:PGSSLROOTCERT=(Resolve-Path .local/global-bundle.pem).Path
if (!$env:POSTGRES_HOST -or !$env:POSTGRES_PASSWORD) { throw 'Faltan parámetros privados de RDS' }
.\.venv\Scripts\python.exe -m datos.comun.base rds
if ($LASTEXITCODE) { throw 'Detén la operación y revisa el acceso con el responsable de RDS' }
$cert=[uri]::EscapeDataString($env:PGSSLROOTCERT)
$env:SPRING_DATASOURCE_URL="jdbc:postgresql://$($env:POSTGRES_HOST):5432/fuego?sslmode=verify-full&sslrootcert=$cert"
```

La comprobación consulta la versión de PostgreSQL y de PostGIS disponible, la sesión TLS y `rds.force_ssl`. Exige que se rechace una conexión sin cifrar. Si falta acceso, pide revisar el grupo de seguridad. Si Flyway falla por permisos del administrador gestionado, detén la publicación y consulta al responsable.

| Usuario | Uso |
| --- | --- |
| `fuego` | Migraciones y administración |
| `fuego_carga` | Lectura, inserción, actualización y borrado en tablas de la aplicación |
| `fuego_lectura` | Lectura para consultas y API |

Aplica las migraciones **primero**. En RDS, comprueba antes que la versión del código que las contiene ya está en `main` y que hay copia de seguridad. Compila en esa rama y ejecuta el JAR sin servidor web como en el arranque local. Si una migración nueva queda por detrás de la última compartida, corrige su fecha antes de integrarla. Nunca renumeres una migración ya publicada.

Para inicializar los usuarios, proporciona `FUEGO_CARGA_PASSWORD` y `FUEGO_LECTURA_PASSWORD` como variables privadas distintas. El [script SQL](../infra/usuarios.sql) es repetible, aplica los permisos actuales y los [predeterminados para objetos futuros](https://www.postgresql.org/docs/17/sql-alterdefaultprivileges.html) creados por `fuego`. El comando también rota las contraseñas si se cambian esas variables.

```powershell
$env:PGPASSWORD=$env:POSTGRES_PASSWORD
psql -X -v ON_ERROR_STOP=1 -h $env:POSTGRES_HOST -p $env:POSTGRES_PORT -d fuego -U fuego -f infra/usuarios.sql
if ($LASTEXITCODE) { throw 'Revisa los permisos de administración' }
.\.venv\Scripts\python.exe -m datos.comun.base permisos
```

### Carga

Ejecuta con el usuario de carga, desde el equipo con los [resultados y municipios preparados](HISTORICO.md). En RDS espera a la integración y revisión. En desarrollo comprueba dos veces la carga. Los scripts reutilizan las huellas existentes.

```powershell
$env:POSTGRES_USER='fuego_carga'
$env:POSTGRES_PASSWORD=$env:FUEGO_CARGA_PASSWORD
.\.venv\Scripts\python.exe -m datos.comun.municipios --cargar
if ($LASTEXITCODE) { throw 'Carga municipal interrumpida' }
foreach ($modulo in 'datos.historico.postgis','datos.historico.validacion.postgis') {
    .\.venv\Scripts\python.exe -m $modulo
    if ($LASTEXITCODE) { throw "Carga interrumpida en $modulo" }
}
$env:POSTGRES_USER='fuego_lectura'
$env:POSTGRES_PASSWORD=$env:FUEGO_LECTURA_PASSWORD
$env:SPRING_FLYWAY_ENABLED='false'
.\.venv\Scripts\python.exe -m datos.comun.base inventario
mvn -f backend/pom.xml spring-boot:run
```

El control espera un lote, 28.908 incendios originales y cuatro ejecuciones activas. Avisa si se superan 10 GB. La publicación de fichas, municipios de cada grupo, cruces y métricas se confirma en una sola transacción. Con el perfil lector es imprescindible `SPRING_FLYWAY_ENABLED=false`.

## Copias privadas y S3

Haz una copia semanal y antes de cada migración. Usa el usuario administrador, un cliente compatible y una ubicación privada. El comando usa `pg_dump -Fc`, registra la huella y cuenta las filas por tabla sobre la misma instantánea. Restaura únicamente una copia propia y de confianza desde otra consola con la configuración **local**. Se crea una base nueva sin sobrescribir las existentes.

```powershell
.\.venv\Scripts\python.exe -m datos.comun.copias crear
# En la consola local, usa la ruta de la copia que acabas de verificar.
.\.venv\Scripts\python.exe -m datos.comun.copias restaurar copias/FECHA/fuego.dump
```

La restauración rechaza destinos remotos y verifica las tablas de `public`. No restaura cuentas ni permisos. Comprueba los roles por separado.

Genera el inventario una vez actualizado el visor y antes de preparar la subida manual al bucket privado. Conserva el manifiesto local como referencia independiente.

```powershell
.\.venv\Scripts\python.exe -m datos.comun.archivos --copiar
.\.venv\Scripts\python.exe -m datos.comun.archivos --verificar RUTA_DE_LA_COPIA
```

`copias/s3/inventario.csv` contiene rutas locales, objetos, tamaños y huellas. `copias/s3/SHA256SUMS` usa las rutas de destino. La opción `--copiar` prepara copias independientes y comprueba su contenido. Si una copia anterior difiere, consérvala aparte antes de repetir. Sin esa opción solo se genera el inventario.

Desde el navegador sube manualmente las tres carpetas de `copias/s3/` al bucket privado. `originales/` contiene VIIRS y las descargas, `resultados/` conserva la estructura de salida y `revisiones/` contiene las muestras. Conserva las revisiones cumplimentadas bajo `revisiones/revisiones/`. No subas IberFire, secretos, entornos locales ni carpetas temporales. Si falta la carpeta de revisiones cumplimentadas, la revisión sigue pendiente.
