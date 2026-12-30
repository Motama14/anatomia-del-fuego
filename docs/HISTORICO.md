# Histórico de incendios con VIIRS

El catálogo base lee exclusivamente los CSV locales `datos/VIIRS/**/fire_*.csv`. Mantiene intactos los originales y no consulta ningún servicio geográfico. Los datos de entrada y las salidas locales están excluidos de Git. La [validación](validacion/informe.md) usa las descargas de referencia por separado.

## Cómo usarlo

Si ya existe [el visor local](../datos/salida/visor.html), ábrelo con doble clic en un navegador con WebGL 2. Empieza en el modelo **original** y el selector permite cambiar al ajustado. Selecciona un año o un intervalo y combina origen, provincia, estado y uso del suelo. La exportación guarda la selección actual. La cobertura de EFFIS se refiere a las referencias de más de 30 ha del periodo 2016–2025 y al modelo seleccionado. No se recalcula al filtrar.

La ficha de un grupo confirmado muestra las hectáreas declaradas por cada referencia, sin sumarlas. Pueden corresponder a partes diferentes de un episodio o a varias observaciones del mismo incendio. La extensión no se deduce del número de focos. El visor autónomo pasó de 38.634.627 a 57.165.729 bytes al incluir los nuevos resultados.

### Mapas y relieve

El visor muestra **España peninsular y Baleares**. El zoom mínimo encuadra el territorio completo y el desplazamiento se limita para mantener visible parte del territorio. La línea de costa y las fronteras se incluyen en el HTML y recortan todas las vistas. El botón de encuadre recupera la vista general.

El visor excluye los descartados y aplica el contorno al punto representativo del grupo. En el lote validado quedan visibles 26.667 grupos del original y 60.246 del ajustado. La lista, los contadores, las barras y el CSV usan ese mismo criterio. El filtro por provincia tiene en cuenta todos los focos del grupo. La API y el informe conservan el ámbito de validación previo al recorte visual.

El [contorno local](../frontend/src/assets/espana.geojson) es una obra derivada de [Unidades Administrativas 2026 del IGN](https://api-features.ign.es/collections/administrativeunit), [CC BY 4.0](https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf). Se unieron las unidades y se simplificaron sus bordes para su visualización. Se omiten islotes y huecos menores de unos 5.000 m². Los nombres de localidades utilizan un contorno más ligero. Para regenerarlo, guarda la [consulta de comunidades autónomas](https://api-features.ign.es/collections/administrativeunit/items?nationallevel=https%3A%2F%2Finspire.ec.europa.eu%2Fcodelist%2FAdministrativeHierarchyLevel%2F2ndOrder&limit=25&f=json) en `datos/descargas/ign-autonomias.geojson`, ejecuta `python -m datos.historico.contorno` y vuelve a compilar el frontend. La ejecución normal utiliza el contorno ya incluido.

Arriba a la izquierda puedes elegir **Oscuro** (inicial) o **Claro** para ver los focos sobre OpenStreetMap. **Relieve** activa o desactiva el sombreado topográfico en cualquiera de los dos estilos. El sombreado representa la elevación del terreno en 2D. No interviene en la detección ni en la validación. Cambiar de capa conserva el zoom, los filtros y la ficha. El visor recuerda la vista si el navegador permite guardar preferencias.

**Cuadrícula** permite trabajar sin internet. Si falla el fondo en línea, el visor vuelve a esta vista. Si falla solo el relieve, se mantiene el mapa base. Para reintentar después de recuperar la conexión, pulsa el botón de la vista deseada.

Los mapas claro y oscuro consultan [OpenFreeMap](https://openfreemap.org/quick_start/) con el esquema [OpenMapTiles](https://openmaptiles.org/) y datos de [© colaboradores de OpenStreetMap](https://www.openstreetmap.org/copyright). El relieve utiliza [Terrain Tiles de Mapzen en AWS](https://registry.opendata.aws/terrain-tiles/) en formato Terrarium, con datos europeos de Copernicus EU-DEM financiados por la Unión Europea y datos globales de USGS y NOAA. Consulta los [créditos de las elevaciones](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). Los servicios externos reciben solicitudes de teselas de la zona visible y de tipografías. Las fichas de incendios y los CSV se procesan por separado y no se envían a esos servicios.

### Primer procesamiento en una carpeta sin resultados

Usa PowerShell desde la raíz. Se ha probado con Python 3.9.0, pyproj 3.6.1, psycopg 3.2.13 y Node.js 24.21.0. El visor usa React 19 con TypeScript, Vite 7 y MapLibre. En el lote ya validado conserva las salidas y ejecuta solo las pruebas o la compilación del frontend.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r datos/requirements.txt
.\.venv\Scripts\python.exe -m datos.historico
.\.venv\Scripts\python.exe -m unittest discover -s datos/tests -v
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

La instalación inicial de dependencias y las capas cartográficas en línea requieren conexión. El procesamiento se puede ejecutar sin Node.js. Después de cambiar los CSV o los parámetros, repite el procesamiento y la compilación para actualizar el visor.

### Archivos que puedes regenerar

Al cerrar los servidores puedes retirar `backend/target/`, `frontend/dist/`, `frontend/public/historico/` y las carpetas `__pycache__/`. Maven vuelve a crear `target/` al compilar. El comando `npm.cmd --prefix frontend start` prepara las copias para desarrollo en `public/historico/`. Con `npm.cmd --prefix frontend run build` los datos se copian directamente en `dist/historico/` y se empaqueta el visor de `datos/salida/`.

Conserva las fuentes locales, `datos/salida/` y `docs/validacion/`. Ahí están los parámetros congelados, las muestras y las revisiones que se necesitan para reproducir el análisis.

### Archivos en `datos/salida/`

| Archivo | Contenido |
| --- | --- |
| `incendios.csv` | Una fila por grupo probable, con identificador estable mientras se conserve la observación de referencia |
| `focos.csv` | Una fila por foco válido, con identificador de grupo y función dentro de él. Los aislados tienen el identificador vacío |
| `resumen.json` | Fechas de cada archivo, parámetros, descartes, recuentos por satélite y desglose anual |
| `incendios.geojson` | Puntos en EPSG:4326, en orden longitud y latitud, para cargar en un SIG |
| `incendios.json` | Fichas con el formato de la [API](openapi.yaml) |
| `visor.html` | Aplicación autónoma generada por la compilación del frontend |

## Criterios de procesamiento

1. **Lectura.** Se usa la columna `satellite` para reconocer SNPP, N20 y N21. Se interpreta `acq_date` y `acq_time` en UTC. Se valida cada fila y se informa del archivo y la línea en caso de error. Una detección repetida del mismo satélite en la misma coordenada y minuto cuenta una sola vez. Prevalece el archivo revisado sobre NRT.
2. **Limpieza.** La primera versión excluye Canarias mediante el rectángulo de [configuración](../datos/historico/config.json), descarta confianza baja y conserva el tipo 0 cuando el archivo declara el tipo. Los registros NRT sin tipo se conservan como provisionales. El tipo 0 es compatible con fuego de vegetación y puede incluir quemas agrícolas.
3. **Persistencia.** Se proyectan las coordenadas a EPSG:25830. Se descartan celdas cuadradas de 500 m con detecciones en al menos 30 días UTC distintos de un mismo año. Se cuentan todas las fuentes de confianza nominal o alta, incluidas las fijas, para detectar persistencia también en NRT. Es una heurística configurable que puede ocultar episodios reales prolongados.
4. **S-NPP.** ST-DBSCAN con mínimo de dos observaciones contando el propio punto. Dos vecinos se enlazan si están a la vez a un máximo de 1.500 m y 48 horas. Con este mínimo basta encontrar componentes conexas. Los límites son por pareja y un grupo enlazado puede durar más de 48 horas.
5. **Apoyo NOAA.** Cada foco NOAA con vecinos S-NPP se asigna a un único vecino que minimiza `(distancia / radio)² + (desfase / ventana)²`. Un S-NPP aislado con un vecino NOAA ya reúne dos observaciones. Se registran estas coincidencias como apoyo.
6. **Relleno NOAA.** Se enlazan los demás vecinos NOAA en orden temporal, sin fusionar dos componentes S-NPP. Pueden prolongar el grupo o constituir uno independiente. Se conservan aparte las observaciones que siguen aisladas.
7. **Ficha.** El punto representa el foco S-NPP con mayor FRP. Si falta S-NPP, se elige el de mayor FRP de NOAA. La potencia máxima en MW, el inicio y el fin abarcan todos los satélites del grupo. La FRP mide potencia radiativa observada. La posición representa una detección, y no permite inferir el punto de ignición ni las hectáreas quemadas.

El radio, la ventana temporal y la persistencia se ajustan en `datos/historico/config.json`. La opción `--config ruta.json` permite probar otra configuración. El mínimo de dos observaciones es una decisión del algoritmo. El proyecto reserva 2025 para la evaluación de prevención. Aquí solo se aplica el mismo procesamiento descriptivo a todos los años, sin ajustar parámetros con 2025.

## Lectura de los resultados

La cobertura cambia a lo largo de la serie. S-NPP empieza el 20 de enero de 2012, NOAA-20 el 1 de abril de 2018 y NOAA-21 el 1 de marzo de 2023. El archivo definitivo llega hasta septiembre de 2026 y los NRT hasta el 2 de noviembre de 2026. Los años extremos están incompletos. La incorporación de satélites aumenta las oportunidades de detección y afecta a las comparaciones interanuales.

El gráfico asigna cada grupo al año de su primera observación en hora de Madrid. Los filtros de fechas incluyen grupos en curso que se solapan con el intervalo. Un grupo iniciado en diciembre puede aparecer al consultar enero del año siguiente.

Los CSV de VIIRS por sí solos no determinan municipios, recurrencia municipal, uso del suelo ni superficie quemada. El catálogo base conserva el estado `probable`. La validación añade las referencias, CORINE y los municipios por separado.

## Validación del histórico

En `docs/validacion/` encontrarás el [informe](validacion/informe.md), la [cobertura](validacion/cobertura.csv), las muestras y los pesos. Los desgloses están en [tablas](validacion/tablas/) y las figuras en [graficas](validacion/graficas/).

El [informe](validacion/informe.md) recoge los años, campos, supuestos, enlaces y huellas SHA-256 de esta entrega. Deja en `datos/descargas/` los archivos sin descomprimir. La validación trabaja en local y nunca envía formularios. Conserva estas copias para reproducir los resultados, ya que las fuentes se actualizan.

| Archivo | Procedencia |
| --- | --- |
| `effis.zip` | [Perímetros de EFFIS](https://forest-fire.emergency.copernicus.eu/downloads/data.request.form/effis_layer.zip) |
| `esfire30.zip` | [ESFire30 con fecha MODIS](https://zenodo.org/records/18451006/files/ESFire_MODIS_date.zip?download=1) |
| `Xml_20261227_190011.zip` | [Exportación XML de EGIF](https://servicio.mapa.gob.es/incendios/Search/Publico) facilitada por el usuario. El nombre se configura en [config.json](../datos/historico/validacion/config.json) |
| `sin_datos.json` | Respuesta de [FIRMS](https://firms.modaps.eosdis.nasa.gov/api/missing_data/?action=fetch_data) a la petición GET con cabecera `X-Requested-With` de valor `XMLHttpRequest` |

Solo para una primera validación sin cruces anteriores, ejecuta desde la raíz en PowerShell

```powershell
.\.venv\Scripts\python.exe -m datos.historico.validacion
.\.venv\Scripts\python.exe -m unittest discover -s datos/tests -v
npm.cmd --prefix frontend run build
```

La primera ejecución fija los parámetros con 2022. Las siguientes leen `datos/salida/validacion/parametros_congelados.json`. En esa carpeta se guardan las fichas y los cruces de cada modelo y serie, las referencias, las huellas de control y los grupos fuera del ámbito. El valor de `desplazamiento` en los cruces es el signo del control temporal. El valor cero identifica las coincidencias que se utilizan para asignar el estado. El indicador de evaluabilidad por serie restringe los denominadores. Solo se usa la validación en el visor si corresponde al lote compilado. El selector de modelo cambia la agrupación y restablece los filtros. La opción de origen «Solo S-NPP» filtra grupos de la serie mixta. Para las tendencias usa la serie reagrupada `snpp` del informe.

### Municipios, suelo y recurrencia

El lote actual ya contiene los resultados. Se conservaron los parámetros de 2022. La relación de focos del original con todos los sensores procede de `focos.csv`. Para las otras tres series se reconstruyeron únicamente las asignaciones, comprobando identificadores, cantidades y campos de las fichas antes de guardarlas. Las líneas de `datos/salida/validacion/asignaciones/` siguen el orden de los focos en el ámbito. Reutiliza esas asignaciones.

Los [recintos del IGN](https://api-features.ign.es/collections/administrativeunit) se descargaron el 29 de diciembre de 2026. El inventario en `datos/descargas/ign-municipios/` conserva fechas, consultas y huellas SHA-256 por página. Se procesaron 8.042 municipios de 48 provincias, excluyendo Canarias, Ceuta y Melilla y separando 88 territorios especiales. La superficie se calcula en EPSG:25830. La superficie forestal municipal permanece vacía, pues la clasificación por foco no aporta la extensión forestal del municipio.

Se cruzaron 313.869 focos. De ellos, 1.505 se asignaron por proximidad estrictamente inferior a 1 km y 406 quedaron fuera. Ante una frontera exacta se elige el menor código INE entre los que cubren el punto. Gana el municipio con más focos. Desempata el punto representativo y, si persiste el empate, el código. Los [totales provinciales](validacion/tablas/provincias.csv) cuentan solo la provincia principal.

Para reproducir el trabajo en otra copia del lote, utiliza los GeoPackage de [CORINE del CNIG](https://centrodedescargas.cnig.es/CentroDescargas/corine-land-cover). Conserva los ZIP en `datos/descargas/` y extrae con 7-Zip `CLC2012_ES.gpkg` y `CLC2018_ES.gpkg` en `.work/clc/`. Se leen las capas de ocupación CLC12_ES y CLC18_ES en EPSG:25830. Los arcos de 175 geometrías de la segunda capa se convierten en tramos con PostGIS local. Configura primero la [base local](BASE_DE_DATOS.md).

```powershell
.\.venv\Scripts\python.exe -m datos.comun.descargar_ign
.\.venv\Scripts\python.exe -m datos.comun.municipios
.\.venv\Scripts\python.exe -m datos.historico.validacion.asignaciones
.\.venv\Scripts\python.exe -m datos.historico.validacion.territorio
.\.venv\Scripts\python.exe -m datos.historico.validacion.suelos 2012
.\.venv\Scripts\python.exe -m datos.historico.validacion.suelos 2018
.\.venv\Scripts\python.exe -m datos.historico.validacion.enriquecer --corine
.\.venv\Scripts\python.exe -m datos.historico.validacion --solo-informe
npm.cmd --prefix frontend run build
```

La edición se elige según el inicio UTC del grupo, incluso si cruza de año. Se compara el área cubierta por cada [clase](../datos/historico/validacion/corine.json) dentro de 190 m alrededor del foco. Cada foco con datos tiene un voto en su grupo. Los empates dan `mixto`. El uso urbano permanece visible. Los estados de antes y después figuran en [la tabla de cambios](validacion/tablas/estados_antes_despues.csv).

La consulta `GET /municipios/49003/recurrencia?modelo=ajustado` devuelve una fila anual de 2012 a 2026. Usa los grupos detectados de la serie S-NPP, por año de inicio en Madrid, sin duplicar grupos dentro de un municipio. El modelo por defecto de la API es el original. Se indican los dos años extremos incompletos y el corte de 15 días en 2022. Prevención calcula su propia recurrencia con IberFire.

### Revisión

Los CSV de revisión quedan fuera de Git. La [guía de una página](validacion/GUIA_REVISION.md) indica cómo revisar sin consultar el estado automático. Guarda las dos copias cumplimentadas bajo `docs/validacion/revisiones/`. Para recalcular la fiabilidad sin rehacer los cruces ni sobrescribir las revisiones ejecuta

```powershell
.\.venv\Scripts\python.exe -m datos.historico.validacion --solo-informe --revisiones docs/validacion/revisiones/principal.csv docs/validacion/revisiones/doble.csv
```

La plantilla del informe documenta las características de los archivos inspeccionados y el barrido de este lote. Si cambian las entregas, revisa las fechas, los campos y las notas de la plantilla antes de publicar un nuevo informe.

## API y PostGIS opcionales

Se ha probado con Java 17, Maven 3.9, Spring Boot 3.5.16, PostgreSQL 17.12 y PostGIS 3.5.3. Usa una base PostgreSQL con PostGIS instalado y permisos para que Flyway cree el esquema. Define `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD` en las terminales de Java y Python. Los valores predeterminados son localhost, 5432, fuego y fuego. La contraseña es obligatoria.

1. Ejecuta `mvn -f backend/pom.xml test` y `mvn -f backend/pom.xml spring-boot:run`. Espera a que Flyway aplique la migración.
2. Sigue el [orden de carga](BASE_DE_DATOS.md#carga) para publicar municipios, catálogo y series validadas. Repetir una carga idéntica reactiva su lote sin duplicar filas.
3. Prueba `GET http://localhost:8080/historico?desde=2024-07-01&hasta=2024-07-31&provincia=49` y `GET /historico/{id}`. Las fechas se interpretan como días de Madrid. El filtro devuelve 400 con códigos fuera del ámbito y 503 si todavía falta la asignación del lote activo. El campo y el filtro `estado` usan la validación activa `original/todos` y admiten `probable`, `confirmado` y `posible_quema`. Sin validación activa, o en los grupos fuera de su ámbito, se usa el estado del catálogo base. Los descartados no aparecen en la lista y su ficha devuelve 404.
4. Con `npm.cmd --prefix frontend start`, abre `http://localhost:4200/?api` para usar la API a través del proxy de Vite. En `http://localhost:4200/` el visor React lee las fichas locales copiadas al arrancar. La compilación genera la web en `frontend/dist/` y, si hay datos locales, el archivo autónomo `datos/salida/visor.html`.
5. Para publicar la validación ya calculada en el mismo lote, ejecuta `python -m datos.historico.validacion.postgis`. La ruta `GET /historico/validacion?modelo=original&serie=todos` admite también `modelo=ajustado` y `serie=snpp`. Las fichas se guardan en `incendio_validado` por ejecución, de modo que el mismo identificador puede tener estados distintos sin modificar las tablas originales.
