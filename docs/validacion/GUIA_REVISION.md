# Revisión visual de detecciones de fuego

Usa solo tu copia del CSV de revisión y las imágenes de satélite. La primera persona revisa 300 filas. La segunda recibe 50 casos compartidos en un archivo aparte. Trabajad por separado, sin ver la clasificación automática ni las respuestas de la otra persona.

## Cómo revisar una fila

1. Abre el enlace de `visor` en [Copernicus Browser](https://browser.dataspace.copernicus.eu/). Comprueba latitud, longitud y fecha. La posición representa un foco de calor y puede estar desplazada del área afectada.
2. Usa Landsat antes de 2017 y Sentinel-2 a partir de ese año. Busca una escena despejada anterior al inicio y otra posterior al fin. Si hay nubes, amplía el intervalo sin perder de vista otros cambios de la zona.
3. Compara el mismo encuadre. Busca cambios de vegetación y marcas de combustión. Comprueba el entorno, la continuidad de las manchas y los límites de las parcelas. Si la imagen no permite decidir, registra la incertidumbre.
4. Rellena únicamente `etiqueta`, `revisor` y `notas`. Usa un identificador de revisor consistente. Anota las fechas de las escenas, la evidencia y cualquier limitación. Conserva los demás campos y guarda el CSV en UTF-8.

| Etiqueta | Criterio y ejemplo ilustrativo |
| --- | --- |
| `incendio` | Se aprecia una cicatriz nueva de fuego sobre vegetación silvestre, por ejemplo una mancha irregular que atraviesa una ladera arbolada. |
| `quema_agricola` | Se observa combustión asociada a una labor agrícola, por ejemplo restos quemados que siguen varias franjas dentro de un cultivo. |
| `industria` | La señal se puede atribuir a una instalación térmica visible y persistente, por ejemplo un horno en un complejo industrial. |
| `otro` | Se identifica otra causa y puede explicarse en las notas, por ejemplo una quema en un vertedero. |
| `no_se_ve` | La evidencia es insuficiente. Puede haber nubes, imágenes demasiado alejadas de la fecha o cambios ambiguos. |

## Entrega

Guarda las respuestas en `docs/validacion/revisiones/principal.csv` y `docs/validacion/revisiones/doble.csv`. No cambies los identificadores. Antes de calcular la fiabilidad, comparad los 50 casos comunes y documentad los desacuerdos conservando las respuestas independientes. No publiques los CSV en Git.
