# Anatomía del Fuego

Plataforma web que reúne datos públicos para ayudar a los servicios de emergencias antes, durante y después de un incendio forestal en España.

> El histórico VIIRS y su validación están disponibles en local. Para ver el mapa, abre `datos/salida/visor.html` con doble clic. La prevención y la respuesta siguen en diseño.

**Documentos relacionados**

- [`docs/HISTORICO.md`](docs/HISTORICO.md) explica el procesamiento de los CSV de `datos/VIIRS/`.
- [Validación del histórico](docs/validacion/informe.md) recoge la cobertura por referencia y la muestra de revisión.
- [Base de datos y copias](docs/BASE_DE_DATOS.md) explica el desarrollo local, los permisos y la publicación.
- [Estado y pendientes](docs/ROADMAP.md) distingue las pruebas locales de la revisión y el despliegue.
- [Fuentes de datos](docs/FUENTES_DE_DATOS.md) recoge las fuentes previstas y sus limitaciones.
- [`docs/openapi.yaml`](docs/openapi.yaml) contiene el contrato de la API implementada.

## Contenido

1. [Qué hace](#qué-hace)
2. [Reglas para agentes de código](#reglas-para-agentes-de-código)
3. [Arquitectura](#arquitectura)
4. [Estructura del repositorio](#estructura-del-repositorio)
5. [Puesta en marcha](#puesta-en-marcha)
6. [Modelo de datos](#modelo-de-datos)
7. [Función 1: histórico](#función-1-histórico)
8. [Función 2: prevención](#función-2-prevención)
9. [Función 3: respuesta](#función-3-respuesta)
10. [Seguridad](#seguridad)
11. [Modo demo](#modo-demo)
12. [Pruebas](#pruebas)
13. [Flujo de trabajo en GitHub](#flujo-de-trabajo-en-github)
14. [Decisiones y pendientes](#decisiones-y-pendientes)

## Qué hace

| Momento | Función | Resultado |
| --- | --- | --- |
| Después | 1. Histórico | Dónde, cuándo y con qué frecuencia ha ardido cada zona |
| Antes | 2. Prevención | Qué municipios deberían prepararse primero |
| Durante | 3. Respuesta | Un clic registra un incendio y da un informe para planificar |

**Usuario principal:** los servicios de emergencias. Alcaldes y ciudadanía tienen vistas más sencillas.

**Orden de construcción:** base común → respuesta mínima → histórico y prevención en paralelo → integración. La respuesta es lo que diferencia al proyecto.

**Fuera de la v1:** Canarias, predicción de incendios concretos, simulación física del fuego y aplicación móvil.

### Glosario

- **Foco:** punto de calor detectado por satélite. No siempre es un incendio.
- **Incendio histórico:** grupo de focos cercanos en espacio y tiempo.
- **Incidente:** incendio activo que registra una persona de emergencias.
- **Peligro:** nota de 0 a 100 de lo propenso que es un municipio a arder.
- **Exposición:** nota de 0 a 100 de la población y viviendas cerca del monte.
- **Prioridad:** peligro × exposición / 100.
- **FWI:** índice meteorológico canadiense de peligro de incendio.

## Reglas para agentes de código

Lee esta sección antes de cambiar nada.

1. **Trabaja en una sola tarea** del roadmap y en las carpetas de esa función. No refactorices código ajeno a la tarea.
2. **Acuerda antes el contrato.** Si cambias un endpoint, actualiza `docs/openapi.yaml` en el mismo pull request.
3. **Python y Java no se llaman entre sí.** Python escribe en PostGIS y Spring Boot lee de ahí.
4. **El esquema es de Flyway.** Python no crea ni modifica tablas. No edites una migración que ya esté en `main`: crea otra.
5. **No subas datos ni claves.** Las descargas van en `datos/descargas/` y las claves en `.env`.
6. **No inventes datos.** Si una fuente falla, devuelve "no disponible". Nunca rellenes con valores de ejemplo fuera de las pruebas.
7. **Respeta los parámetros de este documento.** Son valores iniciales para calibrar: ponlos en configuración, no repartidos por el código.
8. **No mezcles años en la prevención.** El corte entre entrenamiento y validación es siempre por fechas.
9. **No uses 2025 para ajustar nada.** Se reserva para una única prueba final.
10. **Pregunta antes** de añadir una dependencia grande, cambiar el stack o borrar datos.

### Convenciones técnicas

- **Idioma:** español en nombres de dominio, interfaz y documentación.
- **Nombres:** `snake_case` en SQL y Python; `camelCase` en Java, TypeScript y JSON.
- **Coordenadas:** se guardan en EPSG:4326. Distancias y áreas se calculan en EPSG:25830. IberFire y CORINE vienen en EPSG:3035.
- **GeoJSON:** el orden es `[longitud, latitud]`.
- **Fechas:** se guardan en UTC, se envían en ISO 8601 y se muestran en hora de Madrid.
- **Unidades:** viento en km/h, distancias en km o m, superficie en ha. La unidad va en el nombre del campo, como `velocidadVientoKmh`.

### Definición de terminado

- Compila y pasan las pruebas.
- Tiene pruebas de la lógica importante.
- Funciona con `fechaSimulada` si consulta datos que dependen de la hora.
- La documentación y el contrato están actualizados.
- Otra persona puede ejecutarlo siguiendo este README.

## Arquitectura

```mermaid
flowchart LR
    F[Fuentes de datos] --> P[Scripts de Python]
    P --> DB[(PostgreSQL + PostGIS)]
    DB <--> API[API Spring Boot]
    OM[Open-Meteo] --> API
    API --> WEB[Web React + MapLibre]
```

| Parte | Tecnología | Responsabilidad |
| --- | --- | --- |
| `datos/` | Python | Descargar, limpiar, agrupar focos, calcular el riesgo y cargar en PostGIS |
| `backend/` | Spring Boot, Hibernate Spatial, Flyway | API, seguridad, consultas geográficas, elipse e incidentes |
| `frontend/` | React, TypeScript, Vite, MapLibre | Mapa y tres vistas |
| Base de datos | PostgreSQL + PostGIS | Único punto de unión entre Python y Java |

**Por qué Spring Boot y no FastAPI:** el equipo ya lo domina, y la API no necesita ejecutar Python porque el riesgo se calcula por adelantado.

**Despliegue previsto:** API en Cloud Run y web en Firebase Hosting. La demo debe poder ejecutarse también en local y sin internet.

## Estructura del repositorio

### Histórico disponible

```text
anatomia-del-fuego/
├── backend/                     API de Spring Boot
│   └── src/                     Código, migraciones de Flyway y pruebas
├── datos/
│   ├── comun/                   Municipios, permisos, inventarios y copias
│   ├── VIIRS/                   CSV originales de S-NPP, NOAA-20 y NOAA-21
│   ├── descargas/               Referencias de validación y cartografía del IGN
│   ├── historico/               Procesamiento en Python y módulo de validación
│   ├── tests/                   Pruebas del histórico y de la validación
│   ├── salida/                  Catálogo, visor.html y resultados de validación
│   └── requirements.txt
├── docs/                        Guías, fuentes y contrato de la API
│   └── validacion/              Informe, cobertura, muestras, tablas y gráficas
├── frontend/
│   ├── scripts/                 Preparación de datos y empaquetado del visor
│   ├── src/                     Aplicación React y cartografía en assets/
│   └── tests/                   Pruebas del visor
├── infra/                       Usuarios de PostgreSQL
├── docker-compose.yml           PostGIS accesible desde el propio equipo
├── .env.example                 Plantilla local sin secretos
└── README.md
```

Git excluye los archivos locales de `datos/VIIRS/`, `datos/descargas/` y `datos/salida/`, así como las muestras y revisiones manuales. Conserva estas carpetas al limpiar compilaciones. La [guía del histórico](docs/HISTORICO.md) explica cómo regenerar el visor y ejecutar las pruebas.

### Estructura prevista para la plataforma completa

```text
anatomia-del-fuego/
├── backend/                     Spring Boot
│   └── src/main/
│       ├── java/.../
│       │   ├── comun/           seguridad, errores, municipios
│       │   ├── historico/
│       │   ├── prevencion/
│       │   └── respuesta/
│       └── resources/db/migration/
├── frontend/                    React + TypeScript + MapLibre
│   └── src/app/
│       ├── comun/               mapa, login, navegación
│       ├── historico/
│       ├── prevencion/
│       └── respuesta/
├── datos/                       Python
│   ├── comun/                   conexión y carga en PostGIS
│   ├── historico/
│   ├── prevencion/
│   └── descargas/               ignorada por Git
├── docs/
│   ├── ROADMAP.md
│   ├── FUENTES_DE_DATOS.md
│   └── openapi.yaml
├── .github/                     CI y plantillas
├── docker-compose.yml
├── .env.example
└── README.md
```

| Carpeta | Responsable | Revisa |
| --- | --- | --- |
| `historico/` en las tres partes | Compañero | Mota |
| `prevencion/` en las tres partes | Mota | Compañero |
| `respuesta/` y `comun/` del backend | Mota | Compañero |
| `respuesta/` y `comun/` del frontend | Compañero | Mota |
| Migraciones, `openapi.yaml` y `docker-compose.yml` | Los dos, avisando antes | El otro |

## Puesta en marcha

Si tienes el lote validado, abre `datos/salida/visor.html` con doble clic. Para recompilar el visor y probar la aplicación desde la raíz con un entorno virtual activo, ejecuta los siguientes comandos.

```bash
python -m pip install -r datos/requirements.txt
python -m unittest discover -s datos/tests
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
```

La [guía del histórico](docs/HISTORICO.md) distingue el primer procesamiento de las actualizaciones del lote ya validado. Para usar la API sigue la [guía de PostgreSQL](docs/BASE_DE_DATOS.md). Se trabaja con Python 3.9, Node.js 24, Java 17, Maven 3.9, PostgreSQL 17 y PostGIS 3.5.

### Variables de entorno

| Variable | Uso |
| --- | --- |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB` | Conexión a la base de datos |
| `POSTGRES_USER`, `POSTGRES_PASSWORD` | Credenciales de la base de datos |
| `JWT_SECRET` | Firma de los tokens |
| `FIRMS_MAP_KEY` | Clave gratuita de FIRMS |
| `DEMO_MODE` | Permite usar `fechaSimulada` |

## Modelo de datos

Propuesta inicial. Todas las geometrías van en EPSG:4326 y con índice GiST.

### Tablas comunes

| Tabla | Campos principales |
| --- | --- |
| `municipio` | código INE, nombre, provincia, geometría, superficie forestal (ha) |
| `nucleo_poblacion` | nombre, población si se conoce, geometría |
| `via` | tipo, nombre, geometría |
| `punto_agua` | tipo, nombre, geometría |
| `foco` | satélite, fecha de observación, fecha de publicación estimada, confianza, potencia (FRP), clase de suelo, geometría |
| `usuario` | email, hash de la contraseña, rol, activo |

### Tablas por función

| Tabla | Función | Campos principales |
| --- | --- | --- |
| `incendio_historico` | 1 | inicio, fin, geometría, superficie, nº de focos, potencia máxima, estado, municipio |
| `riesgo_municipio` | 2 | municipio, año, peligro, exposición, prioridad, desglose de factores, versión del cálculo |
| `incidente` | 3 | punto, hora de registro, autor, estado, confirmado |
| `incidente_informe` | 3 | incidente, hora, copia de los datos mostrados |
| `incidente_foco` | 3 | incidente, foco |
| `auditoria` | 3 | usuario, acción, entidad, hora, cambio |

## Función 1: histórico

**Objetivo:** convertir focos sueltos en incendios consultables.

**Versión local disponible.** El histórico parte de los CSV de S-NPP, NOAA-20 y NOAA-21 de `datos/VIIRS/`. S-NPP tiene prioridad. El visor abre el modelo original, deja cambiar al ajustado y permite filtrar por fechas, estado, origen, provincia y uso del suelo. Los grupos confirmados muestran la superficie declarada por cada referencia. La revisión de fiabilidad sigue pendiente.

### Proceso

1. **Descargar** focos VIIRS del archivo de FIRMS. MODIS solo si hacen falta años anteriores a 2012.
2. **Filtrar:**
   - Quitar los de confianza baja.
   - Quitar los puntos que se repiten muchos días al año en el mismo sitio.
3. **Agrupar** con una ventana de 48 horas. El modelo original usa 1,5 km y dos focos como mínimo. El ajustado usa 2 km y admite un solo foco.
4. **Contrastar** con EFFIS, ESFire30 y EGIF. Una referencia confirma el grupo incluso en suelo industrial. En ausencia de coincidencias se descarta el industrial y se marca el agrícola o un único foco como posible quema. El suelo urbano se conserva.
5. **Localizar** los focos con los recintos del IGN y clasificar el suelo con CORINE 2012 o 2018. La recurrencia municipal usa solo la serie homogénea S-NPP.

### API

| Endpoint | Devuelve |
| --- | --- |
| `GET /historico?desde&hasta&provincia&estado` | Lista filtrada de incendios con su estado validado, sin descartados |
| `GET /historico/{id}` | Ficha de un incendio. Responde 404 si está descartado |
| `GET /historico/validacion?modelo&serie` | Fichas validadas, evidencias y territorios |
| `GET /municipios/{id}/recurrencia?modelo` | Grupos detectados por año y años completos con actividad |

**Pantalla:** mapa con línea temporal, filtros y ficha.

**Terminado cuando** detecta la mayoría de los incendios de EFFIS de un año de prueba y se conoce ese porcentaje.

## Función 2: prevención

**Objetivo:** ordenar los municipios por prioridad. No predice incendios concretos, y la interfaz no debe dar a entender lo contrario.

### Notas

| Nota | Qué mide |
| --- | --- |
| Peligro (0-100) | Recurrencia, vegetación, pendiente y clima medio de años anteriores |
| Exposición (0-100) | Población y viviendas a menos de 400 m de masa forestal |
| Prioridad (0-100) | Peligro × exposición / 100 |

Van separadas porque la exposición no hace que algo arda más. **Solo se valida el peligro.**

IberFire no trae el FWI. La v1 usa la temperatura, la humedad, el viento y la lluvia que sí incluye. El FWI histórico de Copernicus es una mejora opcional.

### Tabla de entrenamiento

- **Fila:** un municipio en un año, unas 8.000 filas por año.
- **Respuesta:** si ardió ese año. Se guarda también la superficie quemada, para la métrica.
- **Variables:** solo lo que se sabía antes de empezar ese año.
- **Normalización:** dividir entre la superficie forestal. Si no, siempre ganan los municipios grandes.

### Reparto de los datos

| Uso | Años | Para qué |
| --- | --- | --- |
| Solo historial | 2008-2011 | Calcular la recurrencia previa |
| Entrenar | 2012-2021 | Ajustar la fórmula y el modelo |
| Validar | 2022-2024 | Elegir entre fórmula y modelo |
| Prueba final | 2025, con EFFIS | Se usa una sola vez |

Tras elegir, se reentrena con 2012-2024 y se prueba con 2025.

### Versiones

1. **Fórmula:** media ponderada de percentiles, con pesos visibles.
2. **Modelo:** LightGBM. Solo sustituye a la fórmula si la supera en la validación.

### Métrica

Porcentaje de la superficie quemada que cae en el 10 % de municipios con más peligro. Se compara con un orden al azar y con usar solo la recurrencia. **Si no supera a la recurrencia, se dice y se usa la recurrencia.**

No uses la exactitud: la mayoría de los municipios no arde cada año, así que responder siempre "no" ya acierta mucho.

### Errores que hay que evitar

- Mezclar los años al azar.
- Usar el tiempo que hizo durante el año que se quiere predecir.
- Usar mapas posteriores. Para 2015 se usa CORINE 2012, no el de 2018.
- Dejar como variable la clase de zona quemada de CORINE.

### API

| Endpoint | Devuelve |
| --- | --- |
| `GET /riesgo/municipios?provincia` | Municipios ordenados por prioridad |
| `GET /riesgo/municipios/{id}` | Notas de un municipio con el desglose de factores |

**Pantalla:** mapa de municipios, desglose de factores y capa aparte con el nivel diario de AEMET.

**Terminado cuando** cada nota se explica en una frase y existe la gráfica de validación.

## Función 3: respuesta

**Objetivo:** de un clic en el mapa a un informe útil en menos de 5 segundos.

### Flujo

1. Un usuario con rol `EMERGENCIAS` pulsa el mapa y confirma. `POST /incidentes` guarda punto, hora y autor.
2. El backend consulta en paralelo:
   - **Viento:** Open-Meteo, actual y próximas 12 h.
   - **Terreno:** pendiente y orientación precalculadas del MDT25.
   - **Entorno:** núcleos a 10 km; accesos y puntos de agua a 5 km, con `ST_DWithin`.
3. Cada bloque aparece cuando llega. Si uno falla, muestra "no disponible" y el resto sigue.
4. Una tarea consulta FIRMS cada 15 min y asocia los focos a menos de 3 km del incidente o de sus focos previos.

### Elipse de avance

Orientativa, a 1, 2 y 3 h. `V` es el viento a 10 m en km/h y `t` las horas.

```text
avance   D  = 0,10 · V · t
relación LB = 1 + 0,0012 · V^2,154
cociente HB = (LB + √(LB² − 1)) / (LB − √(LB² − 1))
largo    L  = D · (1 + 1/HB)
ancho    A  = L / LB
rumbo       = (dirección del viento + 180) mod 360
```

El punto de inicio no es el centro de la elipse: queda cerca de la cola, a `D / HB` de ella. El centro está a `L/2 − D/HB` del inicio, en el sentido del rumbo.

Valores para las pruebas, con `t = 1`:

| V (km/h) | LB | D (km) | L (km) | A (km) |
| --- | --- | --- | --- | --- |
| 10 | 1,17 | 1,0 | 1,32 | 1,12 |
| 30 | 2,82 | 3,0 | 3,10 | 1,10 |
| 50 | 6,48 | 5,0 | 5,03 | 0,78 |

**Límites que hay que mostrar en pantalla:**

- El 10 % es una regla aproximada para vegetación muy seca.
- La v1 ignora la pendiente y los cambios de viento.
- Con más de 50 km/h, limita `V` a 50 al calcular `LB`.
- Con viento casi nulo no hay una dirección fiable: muestra un aviso en lugar de la elipse.
- No sustituye el criterio de los servicios de emergencias.

Los núcleos que toca la elipse salen primero, con distancia y hora estimada.

### API

| Endpoint | Para qué |
| --- | --- |
| `POST /incidentes` | Registrar un incendio |
| `GET /incidentes/{id}/informe` | Obtener el informe |
| `PATCH /incidentes/{id}` | Corregir el punto o cerrar el incidente |
| `GET /incidentes/{id}/eventos` | Recibir cambios en vivo (SSE) |

Ejemplo propuesto de `POST /incidentes`:

```json
{ "longitud": -6.12, "latitud": 41.98 }
```

El autor sale del token y la hora la pone el servidor. No se aceptan en el cuerpo.

**Terminado cuando** el incendio de la demo funciona entero sin internet.

## Seguridad

- Las cuentas se crean solo por invitación. No hay registro público.
- Autenticación con JWT y contraseñas con hash.
- Cada creación o cambio de un incidente queda en `auditoria`.
- La vista ciudadana no muestra incidentes sin confirmar ni datos de sus autores.
- `fechaSimulada` solo funciona con `DEMO_MODE` activado.

| Acción | Público | `RESPONSABLE` | `EMERGENCIAS` |
| --- | --- | --- | --- |
| Ver histórico y riesgo | Sí | Sí | Sí |
| Ver incidentes confirmados | Sí | Sí | Sí |
| Ver incidentes sin confirmar | No | No | Sí |
| Crear y cambiar incidentes | No | No | Sí |

El rol `RESPONSABLE` (alcaldes y cargos públicos) y esta tabla son una propuesta.

## Modo demo

Reproduce un gran incendio real como si ocurriera ahora. El parámetro `fechaSimulada` (ISO 8601):

- Usa el viento archivado de ese momento.
- Oculta los focos que aún no estarían publicados.
- Sustituye a la hora actual en todas las consultas.

En el código, la hora se obtiene siempre de un único servicio de reloj. No llames directamente a la hora del sistema.

La hora de FIRMS es la de observación. Para calcular la ventaja real hay que sumar el tiempo de publicación, que suele ser de hasta unas 3 h. Mídelo antes de dar una cifra.

## Pruebas

| Parte | Qué probar como mínimo |
| --- | --- |
| Elipse | Los valores de la tabla, el rumbo y que el inicio queda dentro |
| Consultas geográficas | Distancias conocidas, con PostGIS real y no simulado |
| Permisos | Que un usuario sin rol no puede crear incidentes |
| Informe | Que un fallo de Open-Meteo no rompe el resto |
| Agrupación de focos | Casos pequeños con resultado conocido |
| Prevención | Que ninguna variable usa datos del año que se predice |
| Modo demo | Que no aparecen focos posteriores a `fechaSimulada` |

Las pruebas no llaman a APIs externas: usan respuestas guardadas.

## Flujo de trabajo en GitHub

`main` funciona siempre y nadie sube cambios directamente a ella.

1. Coger un issue del tablero y asignárselo.
2. Crear una rama corta desde `main`, de uno a tres días de trabajo.
3. Abrir un pull request pequeño con `Closes #12` en la descripción.
4. El otro lo revisa en menos de 24 h.
5. Con la CI en verde y la revisión aprobada, unirlo con *squash* y borrar la rama.

| Elemento | Formato | Ejemplo |
| --- | --- | --- |
| Rama | `tipo/funcion-descripcion` | `feat/historico-agrupar-focos` |
| Commit | `tipo(funcion): descripción` | `feat(prevencion): añadir nota de exposición` |
| Migración | `VAAAAMMDDHHMM__descripcion.sql` | `V202701121030__crear_incidente.sql` |

- **Tipos:** `feat`, `fix`, `docs`, `test` y `chore`.
- **Etiquetas:** `historico`, `prevencion`, `respuesta`, `comun` y `bloqueado`.
- **CI en cada pull request:** compilar y probar `backend`, `frontend` y `datos`.

## Decisiones y pendientes

### Decidido

- Un solo repositorio con Spring Boot, React y Python.
- La prevención es una priorización, no una predicción.
- La prevención calcula la recurrencia con IberFire, no con la función 1.
- La fórmula es la base y el modelo de ML tiene que superarla.

### Por decidir

- [ ] Fecha de entrega y criterios de evaluación del concurso
- [ ] Incendio de la demo. Candidato: Zamora, agosto de 2025
- [ ] Reparto de la base común y la respuesta
- [ ] Quién puede confirmar un incidente
- [ ] Si se usa la EGIF, mencionada en la descripción del concurso
- [ ] Licencia del código
- [x] Versiones de Java, Node.js, Python y PostgreSQL documentadas en las guías
