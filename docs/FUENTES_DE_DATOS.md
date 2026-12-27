# Fuentes de datos

El proyecto necesita diez fuentes, todas gratuitas, y tiene tres opcionales. Enlaces consultados el 26 de diciembre de 2026.

Los datos descargados **no se suben al repositorio**. Van en `datos/descargas/`, que está en `.gitignore`. Lo que se sube son los scripts que los descargan y los cargan en PostGIS.

## Resumen

| Fuente | Función | Acceso | Responsable |
| --- | --- | --- | --- |
| Límites municipales, IGN | Común | Descarga | Mota |
| OpenStreetMap, Geofabrik | Común | Descarga | Mota |
| FIRMS (NASA) | Histórico y respuesta | Archivo y API con clave | Compañero |
| EFFIS (Copernicus) | Histórico y prevención | Descarga o formulario | Compañero |
| CORINE 2018 | Histórico y prevención | Descarga | Compañero |
| IberFire | Prevención | Descarga | Mota |
| Población municipal, INE | Prevención | Descarga | Mota |
| Peligro de incendios, AEMET | Prevención | Descarga diaria | Mota |
| Open-Meteo | Respuesta | API sin clave | Mota |
| MDT25, IGN | Respuesta | Descarga | Mota |

## Base común 

### Límites municipales (IGN)

- **Enlace:** [catálogo](https://datos.gob.es/es/catalogo/e00125901-spaignllm) y [Centro de Descargas](https://centrodedescargas.cnig.es/CentroDescargas/index.jsp)
- **Aporta:** contorno de cada municipio.
- **Formato:** shapefile.
- **Destino:** tabla `municipio`.

### OpenStreetMap (Geofabrik)

- **Enlace:** <https://download.geofabrik.de/europe/spain.html>
- **Aporta:** núcleos, vías, edificios y puntos de agua.
- **Formato:** `spain-latest.osm.pbf`, 1,4 GB.
- **Destino:** tablas `nucleo_poblacion`, `via` y `punto_agua`. Los edificios se usan en la nota de exposición.
- **Cuidado:** los puntos de agua pueden estar incompletos.

## Histórico

### FIRMS (NASA)

- **Enlaces:** [archivo](https://firms.modaps.eosdis.nasa.gov/download/) y [API](https://firms.modaps.eosdis.nasa.gov/api/area/)
- **Aporta:** focos de calor VIIRS y MODIS. El archivo sirve para el histórico y la API para los focos recientes de la respuesta.
- **Formato:** CSV, JSON o shapefile en el archivo; CSV en la API.
- **Acceso:** la API usa una clave gratuita, con un límite de 5.000 transacciones cada 10 min.
- **Ruta de la API:** `/api/area/csv/{MAP_KEY}/{FUENTE}/{ZONA}/{DIAS}/{FECHA}`, con la fecha opcional.
- **Destino:** tabla `foco`.
- **Cuidado:**
  - Un foco no es un incendio. Hay que filtrar y agrupar.
  - La hora es la de observación del satélite, no la de publicación.

### EFFIS (Copernicus)

- **Enlace:** <https://forest-fire.emergency.copernicus.eu/applications/data-and-services>
- **Aporta:** perímetros quemados. Confirma incendios del histórico y da la prueba final de 2025 para la prevención.
- **Acceso:** descarga web. Algunos datos históricos se piden por formulario.
- **Cuidado:** comprobar pronto los perímetros de 2025, porque la respuesta al formulario puede tardar.

### CORINE Land Cover 2018

- **Enlace:** <https://land.copernicus.eu/en/products/corine-land-cover/clc2018>
- **Aporta:** suelo industrial, urbano y agrícola para filtrar focos, y masa forestal para la exposición.
- **Formato:** ráster de 100 m o vectorial, en EPSG:3035.

## Prevención

### IberFire

- **Enlaces:** [datos en Zenodo](https://zenodo.org/records/15225886) y [artículo](https://arxiv.org/abs/2505.00837)
- **Aporta:** incendios, clima, vegetación, pendiente, distancia a carreteras y población.
- **Cobertura:** celdas de 1 km por día, del 1 de diciembre de 2007 al 31 de diciembre de 2024, en EPSG:3035.
- **Formato:** `IberFire.nc` (NetCDF), 29,8 GB en la versión 0.1. Zenodo indica que existe una versión más nueva: mirarla antes de descargar.
- **Destino:** tabla de municipio y año, extrayendo solo las variables necesarias.
- **Cuidado:**
  - La etiqueta `is_fire` sale de EFFIS y deja fuera los fuegos de 5 ha o menos.
  - No incluye Canarias, Ceuta ni Melilla.
  - **No incluye el FWI.**
  - La población llega solo a 2020.
  - Los índices de vegetación tienen muchos huecos, sobre todo desde abril de 2020.
  - CORINE incluye una clase de zona quemada. Hay que quitarla para no filtrar la respuesta al modelo.

### Población municipal (INE)

- **Enlace:** <https://www.ine.es/dynt3/inebase/es/index.htm?padre=1689>
- **Aporta:** habitantes por municipio y año, para la nota de exposición.

### Peligro de incendios (AEMET)

- **Enlace:** <https://www.aemet.es/es/eltiempo/prediccion/incendios>
- **Aporta:** nivel oficial de peligro del día, hasta 7 días vista.
- **Uso:** capa aparte en el mapa. No entrena el modelo.

## Respuesta

### Open-Meteo

- **Enlace:** <https://open-meteo.com/>
- **Aporta:** viento actual y previsto. También tiene previsiones archivadas desde 2021, útiles para el modo demo.
- **Acceso:** sin clave. Menos de 10.000 llamadas al día, 5.000 por hora y 600 por minuto, solo para uso no comercial.

### Modelo digital del terreno MDT25 (IGN)

- **Enlace:** <https://datos.gob.es/es/catalogo/e00125901-spaignmdt25>
- **Aporta:** altitud cada 25 m, para precalcular pendiente y orientación.
- **Formato:** ASCII matriz ESRI (`.asc`), por hojas.

## Opcionales

| Fuente | Para qué serviría |
| --- | --- |
| [FWI histórico, Copernicus](https://ewds.climate.copernicus.eu/datasets/cems-fire-historical-v1) | Añadir el peligro meteorológico al modelo de prevención |
| [EGIF, MITECO](https://www.miteco.gob.es/es/biodiversidad/temas/incendios-forestales/estadisticas-datos.html) | Causas y fuegos pequeños. Es la fuente oficial, pero se publica con años de retraso |
| [ESFire30](https://connectsci.au/wf/article/35/9/WF26035/275906/ESFire30-unravelling-four-decades-of-wildfire) | Perímetros quemados de la España peninsular, de 1985 a 2023 |

## Qué hacer primero

- [ ] Pedir la clave de FIRMS
- [ ] Comprobar los perímetros de 2025 en EFFIS y, si faltan, enviar el formulario
- [ ] Descargar IberFire, reservando al menos 60 GB de disco
- [ ] Descargar los límites municipales y OpenStreetMap

## Licencias y atribución

La web debe tener una página de créditos con todas las fuentes.

| Fuente | Licencia |
| --- | --- |
| IberFire, IGN, Open-Meteo | CC BY 4.0: citar la fuente |
| OpenStreetMap | ODbL 1.0: citar a sus colaboradores y compartir con la misma licencia las bases de datos derivadas que se publiquen |
| AEMET | Uso autorizado citando a AEMET como autora |
| EFFIS, CORINE, INE, FIRMS | Por comprobar |