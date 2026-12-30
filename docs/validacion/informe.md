Entre 2016 y 2025, el sistema ajustado detectó el **83,17 %** de los **2.781** incendios evaluables de más de 30 ha registrados por EFFIS en la Península y Baleares. La fiabilidad está pendiente de revisión humana. Se han preparado 300 casos, 50 de ellos para doble revisión.

# Validación del histórico de incendios

El catálogo original detectó **2.202 de 2.781** referencias de ese tamaño (79,18 %). Con el modelo ajustado son **2.313 de 2.781** (IC del 95 % de 81,74 a 84,52 %, control temporal del 1,42 %). Son 111 referencias adicionales. La descarga de EFFIS comienza en abril de 2016. El total incluye el año de ajuste y no representa una prueba independiente.

**Qué significa la cobertura.** Se cuenta una vez cada referencia con al menos un foco compatible. La cifra depende de la fuente, el tamaño y los años disponibles. Una coincidencia con un perímetro o un parte aporta evidencia. Por sí sola no acredita que un grupo sea un incendio forestal independiente, ni revela qué proporción del catálogo es real.

## Resultado para el mapa

El catálogo de partida contiene 28.908 grupos. Se analizan 28.897 y se conservan aparte los 11 situados al sur de 35,95° N. Este corte de validación se conserva para comparar coberturas. El visor aplica además el contorno del IGN a los puntos representativos y oculta los grupos descartados. El original exige dos focos. El ajustado recupera los aislados. **5.346 de los aislados** coinciden con al menos una referencia.

| Modelo | Serie | Grupos | Un foco | Confirmados | Probables | Posibles quemas | Descartados |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| original | todos | 28.897 | 0 | 10.810 | 4.347 | 11.685 | 2.055 |
| original | snpp | 17.867 | 0 | 8.131 | 2.395 | 6.318 | 1.023 |
| ajustado | todos | 68.564 | 40.084 | 15.797 | 4.312 | 40.446 | 8.009 |
| ajustado | snpp | 48.198 | 30.542 | 13.102 | 2.384 | 27.782 | 4.930 |

El visor abre el modelo original. Al cambiar al ajustado se pueden explorar los casos de un solo foco. La serie `todos` da prioridad a S-NPP y admite el apoyo y relleno de NOAA. Para estudiar tendencias se utiliza la serie de grupos calculada exclusivamente con S-NPP. Ambas series parten de la misma depuración. Los cambios de satélite o de disponibilidad pueden alterar la serie observada.

![Grupos por año de inicio y serie](graficas/series.svg)

[Recuento anual](tablas/anual.csv) · [Mes y suelo](tablas/mes_suelo.csv) · [50 lugares más persistentes de cada año](tablas/lugares_actividad.csv) · [Archivos y columnas VIIRS](tablas/archivos.csv) · [Calendario de ausencias](tablas/dias_sin_datos.csv)

Los recuentos se agrupan por fecha UTC de inicio. La fila `sin_recorte` conserva la base sin validar. El visor usa la hora de Madrid. La limpieza previa de VIIRS ya excluía confianza baja, los tipos distintos de 0 en SP y celdas de 500 m activas al menos 30 días en un año. Los CSV originales conservan esas observaciones. Una coincidencia sin desplazar confirma el grupo, incluso en suelo industrial. Sin coincidencia, se descarta el suelo industrial y se marca como posible quema el suelo agrícola o un único foco. Los demás son probables. Se conserva el suelo urbano. Una ausencia de coincidencias no demuestra que el incendio sea falso.

## Municipios y uso del suelo

Los recintos municipales proceden del [IGN](https://api-features.ign.es/collections/administrativeunit). Se asigna cada foco al municipio que lo contiene, o al más cercano a menos de 1 km. El municipio con más focos es el principal. En un empate se prefiere el del punto representativo. El [reparto provincial](tablas/provincias.csv) cuenta solo la provincia principal. El filtro del visor admite todas las provincias del grupo.

Se utiliza [CORINE Land Cover de Copernicus, distribuido por el CNIG](https://centrodedescargas.cnig.es/CentroDescargas/corine-land-cover). Se elige la edición de 2012 para grupos iniciados hasta 2017 y la de 2018 desde ese año. Cada foco toma el uso de mayor superficie en un radio de 190 m. En el grupo votan los focos con datos. El empate da mixto. La [comparación de estados](tablas/estados_antes_despues.csv) conserva los confirmados y muestra el efecto de añadir suelo. No cambia la cobertura.

| Serie | Grupos | Sin municipio | Sin suelo | Sin suelo (%) |
| --- | ---: | ---: | ---: | ---: |
| original_todos | 28.897 | 30 | 59 | 0,20 |
| original_snpp | 17.867 | 22 | 53 | 0,30 |
| ajustado_todos | 68.564 | 76 | 136 | 0,20 |
| ajustado_snpp | 48.198 | 61 | 128 | 0,27 |

## Cobertura por superficie y fuente

La principal limitación se aprecia en los partes de EGIF de menos de una hectárea. El modelo ajustado con todos los sensores detectó **2.939 de 68.891 (4,27 %)**. En los de más de 500 ha detectó **215 de 244 (88,11 %)**. Esto limita el uso del histórico para contar conatos.

![Estimaciones de cobertura e intervalos del 95 % para cada referencia](graficas/cobertura.svg)

[Tabla completa de cobertura](cobertura.csv) con tamaños, años, periodos, modelos, series y ambos desplazamientos. El corte del titular es estrictamente mayor de 30 ha. En los tramos se incluye el extremo inferior y se excluye el superior, salvo 500 ha que pertenece al intervalo de 100 a 500. Los registros de menos de 5 ha de EFFIS se incluyen en el total y aparecen por separado en el CSV. Las superficies son las declaradas por la fuente.

| Referencia y modelo · todos los tamaños | Aciertos / casos | Cobertura | IC 95 % | Control | Partidas | Fusionados / grupos con coincidencia |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EFFIS · original | 4.799 / 7.328 | 65,49 % | 64,39–66,57 % | 0,85 % | 189 | 590 / 4.250 |
| EFFIS · ajustado | 5.607 / 7.328 | 76,51 % | 75,53–77,47 % | 1,11 % | 171 | 676 / 4.792 |
| ESFire30 · original | 6.335 / 22.653 | 27,97 % | 27,38–28,55 % | 2,35 % | 905 | 1.600 / 4.427 |
| ESFire30 · ajustado | 7.232 / 22.653 | 31,93 % | 31,32–32,54 % | 3,47 % | 1.205 | 1.746 / 5.354 |
| EGIF · original | 8.175 / 102.860 | 7,95 % | 7,78–8,11 % | 0,60 % | 395 | 1.534 / 6.015 |
| EGIF · ajustado | 12.525 / 102.860 | 12,18 % | 11,98–12,38 % | 0,99 % | 406 | 2.076 / 9.537 |

Una referencia **partida** coincide con varios grupos. Un grupo **fusionado** reúne varias referencias de una misma fuente dentro del desglose considerado. Son indicios para revisar la agrupación. Los perímetros pueden estar fragmentados y dos fuegos cercanos pueden tener partes distintos. Las filas de fuentes diferentes no se suman.

## Ajuste y comprobación

Se probaron [54 combinaciones](tablas/ajuste_2022.csv) con los focos de 2022 y EFFIS de ese año. Se exigió que el control temporal y la proporción de fusionados entre grupos con coincidencia subieran como máximo un punto porcentual cada uno sobre el original. Entre las combinaciones admisibles se maximizó la cobertura y se desempató por menos partidas, fusiones y coincidencias desplazadas.

| Agrupación · 48 h | Aciertos / casos | Cobertura | Control | Partidas | Fusionados |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1.500 m · mínimo 2 | 891 / 1.484 | 60,04 % | 0,77 % | 35 | 123 / 792 (15,53 %) |
| 2.000 m · mínimo 2 | 920 / 1.484 | 61,99 % | 0,88 % | 25 | 137 / 750 (18,27 %) |
| **2.000 m · mínimo 1** | **1.094 / 1.484** | **73,72 %** | **1,04 %** | **30** | **149 / 917 (16,25 %)** |

Los parámetros quedaron fijados en **2 km, 48 h, un foco y 750 m para EFFIS** antes de las comprobaciones. Incluir aislados recuperó 174 referencias en 2022 manteniendo el radio de 2 km. También aumentó el número de candidatos a verificar. Los años siguientes de la tabla no se usaron para ajustar nada.

| Año de comprobación · modelo ajustado · todos | Aciertos / casos | Cobertura | IC 95 % | Control | Partidas | Fusionados / grupos |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2015 · EGIF | 799 / 7.558 | 10,57 % | 9,90–11,28 % | 0,70 % | 28 | 128 / 621 |
| 2015 · ESFire30 | 594 / 1.834 | 32,39 % | 30,29–34,56 % | 2,94 % | 56 | 124 / 419 |
| 2019 · EFFIS | 383 / 418 | 91,63 % | 88,58–93,92 % | 1,79 % | 7 | 23 / 357 |
| 2019 · EGIF | 1.793 / 10.755 | 16,67 % | 15,98–17,39 % | 1,21 % | 92 | 312 / 1.292 |
| 2019 · ESFire30 | 850 / 1.845 | 46,07 % | 43,81–48,35 % | 4,09 % | 201 | 247 / 643 |
| 2025 · EFFIS | 1.048 / 1.355 | 77,34 % | 75,04–79,49 % | 1,07 % | 36 | 140 / 889 |

## Periodos del modelo ajustado

| Fuente · periodo · serie | Aciertos / casos | Cobertura | IC 95 % | Control | Partidas | Fusionados / grupos |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EFFIS · 2012-2017 · todos | 393 / 448 | 87,72 % | 84,36–90,45 % | 1,56 % | 24 | 19 / 403 |
| EFFIS · 2018-2023 · todos | 3.588 / 4.762 | 75,35 % | 74,10–76,55 % | 1,18 % | 96 | 452 / 3.004 |
| EFFIS · 2024–2025 · todos | 1.626 / 2.118 | 76,77 % | 74,92–78,52 % | 0,87 % | 51 | 205 / 1.385 |
| EFFIS · 2012-2017 · snpp | 393 / 448 | 87,72 % | 84,36–90,45 % | 1,56 % | 24 | 19 / 403 |
| EFFIS · 2018-2023 · snpp | 2.873 / 4.688 | 61,28 % | 59,88–62,67 % | 0,83 % | 66 | 342 / 2.451 |
| EFFIS · 2024–2025 · snpp | 1.163 / 2.087 | 55,73 % | 53,59–57,84 % | 0,43 % | 38 | 155 / 990 |
| ESFire30 · 2012-2017 · todos | 3.599 / 12.266 | 29,34 % | 28,54–30,15 % | 3,35 % | 530 | 825 / 2.734 |
| ESFire30 · 2018-2023 · todos | 3.633 / 10.387 | 34,98 % | 34,06–35,90 % | 3,62 % | 675 | 921 / 2.620 |
| ESFire30 · 2012-2017 · snpp | 3.599 / 12.266 | 29,34 % | 28,54–30,15 % | 3,35 % | 530 | 825 / 2.734 |
| ESFire30 · 2018-2023 · snpp | 2.791 / 9.477 | 29,45 % | 28,54–30,38 % | 2,71 % | 400 | 679 / 1.964 |
| EGIF · 2012-2017 · todos | 6.704 / 60.068 | 11,16 % | 10,91–11,41 % | 0,96 % | 193 | 1.185 / 4.957 |
| EGIF · 2018-2023 · todos | 5.821 / 42.792 | 13,60 % | 13,28–13,93 % | 1,03 % | 213 | 891 / 4.580 |
| EGIF · 2012-2017 · snpp | 6.704 / 60.068 | 11,16 % | 10,91–11,41 % | 0,96 % | 193 | 1.185 / 4.957 |
| EGIF · 2018-2023 · snpp | 4.198 / 42.052 | 9,98 % | 9,70–10,27 % | 0,69 % | 101 | 656 / 3.210 |

El primer periodo de EFFIS solo incluye desde el 30 de abril de 2016. EGIF llega a 2022 para cobertura. Las series pueden tener distintos denominadores por los días de indisponibilidad. 2026 se desglosa siempre aparte mediante `provisional=True` y no se compara con años completos.

| Avance provisional · ajustado · todos | Aciertos / casos | Cobertura | IC 95 % | Control | Partidas | Fusionados / grupos |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EFFIS · 2026 | 1.535 / 2.151 | 71,36 % | 69,42–73,23 % | 0,84 % | 53 | 236 / 1.127 |

## Criterios de validación

- Se usan fechas UTC y geometrías en ETRS89 / UTM 30N (EPSG:25830). Se mide la distancia mínima al área quemada o al punto de origen. Un foco en el interior de un polígono tiene distancia cero. El mismo foco debe cumplir espacio y tiempo.
- EFFIS exige menos de 750 m y admite desde dos días antes hasta dos días después, con ambos días incluidos. ESFire30 usa menos de 750 m y el mes completo anterior y posterior. EGIF usa menos de 2 km y dos días de margen.
- Se conserva una distancia mínima por par. Solo los pares sin desplazamiento confirman grupos. Se repite el cruce trasladando las fechas 30 días hacia delante y atrás, o tres meses naturales para ESFire30. El control es la media de esas dos coberturas. Es una referencia de coincidencia casual, sensible a los bordes temporales y a la estacionalidad. No estima directamente los falsos positivos.
- Para calcular la cobertura se exige disponibilidad de al menos un satélite de la serie en cada día del intervalo nominal. Con fechas mensuales se exige todo el mes. Una referencia parcialmente cubierta aún puede aportar evidencia a una ficha. Los intervalos de Wilson del 95 % son descriptivos y no modelan la dependencia entre incendios cercanos. Menos de 30 referencias se marcan con `poco_fiable=True`.
- El calendario de [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/api/missing_data/) se aplica por satélite y producto. Los días locales sin focos solo se excluyen si también consta una falta oficial. Hay 15 días seguidos de falta de S-NPP del 27 de julio al 10 de agosto de 2022. NOAA-20 aporta cobertura en ese intervalo. Se excluyen conservadoramente los días marcados por FIRMS incluso si hay observaciones parciales.

## Archivos inspeccionados

| Fuente | Periodo observado y ámbito | Campos y tratamiento |
| --- | --- | --- |
| [VIIRS de NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/download/) | S-NPP desde 20/01/2012, NOAA-20 desde 01/04/2018, NOAA-21 desde 01/03/2023. Los tres llegan a 02/11/2026. | Seis CSV y 483.438 filas. Longitud y latitud en WGS84, `acq_date`, `acq_time`, `satellite`, `confidence`, `frp` y `version`. SP lleva `type` hasta septiembre de 2026. Los NRT desde octubre carecen de ese campo. |
| [EFFIS, Comisión Europea, JRC](https://forest-fire.emergency.copernicus.eu/applications/data-and-services) | 30/04/2016 a 16/12/2026. De 9.569 registros ES se admiten 9.531 tras el recorte. | [Shapefile](https://forest-fire.emergency.copernicus.eu/downloads/data.request.form/effis_layer.zip) en EPSG:4326. Se usan `id`, `COUNTRY`, `FIREDATE`, `FINALDATE` y `AREA_HA`. Fechas por día. Se reparó una geometría inválida. Hay superficies declaradas de 0 ha. El mínimo observado no equivale al límite de detección. [Condiciones](https://forest-fire.emergency.copernicus.eu/about-effis/data-license). |
| [ESFire30, Ochoa y Chuvieco](https://zenodo.org/records/18451006) | 23 capas mensuales de 2001 a 2023, solo España peninsular. 23.546 referencias desde 2012, mínimo observado de 5,04 ha. | [Producto fechado con MODIS](https://zenodo.org/records/18451006/files/ESFire_MODIS_date.zip?download=1) en EPSG:25830. Año con `ID`, `area_ha` y mes corregido de `MODIS` (DDMMAA), desde el primer al último día del mes. Se prescinde de `Date` y de las [causas](https://zenodo.org/records/18449006). [Artículo](https://connectsci.au/wf/article/35/9/WF26035/275906/ESFire30-unravelling-four-decades-of-wildfire). |
| [EGIF del MITECO](https://www.miteco.gob.es/es/biodiversidad/temas/incendios-forestales/estadisticas-datos.html) | Tres XML de 2012 a 2023 aportados por el usuario. 121.155 partes, 841 fuera del ámbito, 126 sin coordenadas verificables y dos con fechas invertidas. Se admiten 120.186. | `numeroparte`, `anio`, `idprovincia`, `deteccion`, `extinguido`, `longitud`, `latitud`, `x`, `y`, `huso`, `iddatum`. Se suman `superficiearboladatotal` y `superficienoarboladatotal` en ha, sin añadir usos agrícolas. Horas sin zona interpretadas como hora de Madrid y convertidas a UTC. |

Los perímetros se deduplican por identificador o por geometría normalizada y fechas en la misma fuente. ESFire30 se emplea bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) con recorte temporal y normalización de fechas. Para EGIF se conserva cada número de parte distinto porque dos inicios pueden compartir día y punto. Cuando falta el fin se usa el inicio. En EGIF se cotejan las coordenadas geográficas con las UTM de los husos 29, 30 o 31, exigiendo una discrepancia inferior a 2 m al proyectar a ETRS89. En 50.246 partes con cotejo válido falta el código de datum y los demás declaran 2. La consistencia numérica permite usar las coordenadas geográficas suministradas, pero no certifica el datum del levantamiento original.

El [buscador de EGIF](https://servicio.mapa.gob.es/incendios/Search/Publico) publica datos consolidados por provincia. Como control adicional se exige presencia de las 48 provincias del ámbito en el año y que todos los partes de cada provincia y año tengan datos utilizables. Eso excluye 2023, con solo 43 provincias, y varias combinaciones anteriores. La integridad externa de los registros no puede demostrarse solo con el XML. Ver [detalle por provincia](tablas/egif_provincias.csv).

## Revisión humana y fiabilidad

Consulta la [guía de revisión visual](GUIA_REVISION.md) antes de empezar.

1. Trabajar con copias de la [muestra de 300](muestra_revision.csv) y la [segunda revisión de 50](muestra_doble.csv). El segundo revisor debe valorar los casos compartidos sin conocer la primera respuesta. Comparar primero esos 50 y acordar criterios si hay discrepancias frecuentes.
2. En el [visor de Copernicus](https://browser.dataspace.copernicus.eu/) verificar las coordenadas y comparar escenas despejadas anteriores y posteriores a la fecha. Usar Landsat antes de 2017 y Sentinel-2 a partir de ese año. Registrar `etiqueta`, `revisor` y `notas` sin consultar el estado automático.
3. Las etiquetas admitidas son `incendio`, `quema_agricola`, `industria`, `otro` y `no_se_ve`. Si las imágenes no permiten decidir, usar la última. Conservar los identificadores.
4. La muestra corresponde a `ajustado/todos` tras excluir los descartados. Semilla 20261227, asignación proporcional por periodo, disponibilidad de suelo, uno o varios focos y año provisional separado. Para este lote se agruparon los usos minoritarios dentro de cada periodo, número de focos y provisionalidad. Los 56 estratos iniciales pasaron a 22, con al menos tres revisiones en cada uno. Los [pesos](estratos.csv) indican cuántos grupos representa cada caso, dividiendo la población de su estrato entre la muestra asignada. La columna `usos_incluidos` recoge las clases agrupadas. El cálculo pondera la proporción de incendios entre casos visibles de cada estrato, publica por separado el porcentaje no visible y estima un intervalo de Wilson con tamaño efectivo de Kish. Los 50 compartidos solo se cuentan una vez. No se calcula fiabilidad si falta un estrato visible.

Para repetir el análisis o incorporar las revisiones, consultar las [instrucciones de ejecución](../HISTORICO.md#validación-del-histórico). La validación no altera los archivos originales. Las descargas quedan fuera de Git.

### Huellas SHA-256 de las entradas de referencia

| Archivo | SHA-256 |
| --- | --- |
| effis.zip | `1d92807c4ebb980c39d7ea7a29ce982afd94e9c28ce71e8313dca82a3e4dda61` |
| esfire30.zip | `7276de385a92bc70ffc8225663bf8b84575532ad73d524bd32c2dee2199be27b` |
| sin_datos.json | `8b9c8d5d1ff198ee84538a38ccc10e3a7870f17806b79ff1735ac3d780b282be` |
| Xml_20261227_190011.zip | `01047a6179cb5116269255f0e8e4cfb13c62c5776184dad6b21be6d5c7d3aecc` |
| CLC2012_GPKG.zip | `694412b41eddf33b4e189f239969d27b9e826d1c56bef0cfd3358dfae64f28b1` |
| CLC2018_GPKG.zip | `735eb97dfe88e39f585ff74aec58863969679781d8aca9efa35bc872b5aecd3c` |
| Inventario de recintos IGN, 2026-12-29 | `c2d84f10c33ca0b17b54875fe30d40a531b894e7fed5db27ceb12afebed7b830` |
