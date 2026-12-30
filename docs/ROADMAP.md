# Seguimiento del histórico

Punto de partida del 27 de diciembre de 2026 en `feat/historico-viirs`, commit `5aa5dcd`. Los cambios se han preparado en ramas locales encadenadas. No se ha actualizado la rama principal.

## Comprobado en local

| Tarea | Resultado |
| --- | --- |
| A1 y A4 | Compose validado con `config -q`. Las cuatro migraciones se han probado desde cero con PostgreSQL 17.12 y PostGIS 3.5.3 para Windows. Un lote y 28.908 incendios originales. |
| A3 | Dos aplicaciones del script de usuarios. Lectura sin escritura y carga sin creación de tablas permanentes. Certificados de RDS fuera de Git. |
| A5 | 8.042 municipios, 48 provincias, sin duplicados ni geometrías inválidas. Preparado en `feat/comun-municipios`. |
| A6 y A7 | Inventario privado con huellas verificables, control EFFIS y restauración en otra base local. |
| B0 | Copia previa de resultados y documentación. Antes de los cambios pasaban 19 pruebas de Python, 3 de Java y 12 del visor. |
| B1 y B2 | Cuatro series enriquecidas con CORINE y el IGN. [Resultados, cobertura y límites](validacion/informe.md). |
| B3 | Recurrencia por municipio y modelo con S-NPP. Pruebas de año de Madrid, provincias secundarias y municipios sin detecciones. |
| B4 | 300 casos y 50 para doble revisión sin etiquetas. 22 estratos y un mínimo de tres casos por estrato. |
| B5 | Visor autónomo con modelo original de inicio, cobertura específica, filtros territoriales y hectáreas por referencia. Probado desde archivo sin conexión. |
| C1 y C2 | 27 pruebas Python, 8 de Java y 14 del frontend. Tres trabajos definidos en [GitHub Actions](../.github/workflows/ci.yml). |

## Próximos pasos

1. Ejecutar el recorrido de [Docker Compose](BASE_DE_DATOS.md) con la imagen exacta `postgis/postgis:17-3.5` en un equipo con Docker o en CI. Este equipo no disponía del motor. El flujo de GitHub Actions todavía no se ha ejecutado en GitHub.
2. Completar la [revisión independiente](validacion/GUIA_REVISION.md) y calcular la fiabilidad ponderada con los dos CSV cumplimentados. Conservar ambas respuestas por separado.
3. Tras la autorización de los responsables, integrar primero el histórico y la base local, luego el cambio municipal en una revisión propia y finalmente las mejoras del histórico. Al integrar, retirar las versiones antiguas de `README_CODE.md` y `FUENTES_DE_DATOS.md` que aún figuran en la raíz de `main`. Sus sucesores son [README.md](../README.md) y [docs/FUENTES_DE_DATOS.md](FUENTES_DE_DATOS.md).
4. Antes de usar RDS, proporcionar el acceso privado al equipo y comprobar la versión, el cifrado y los roles con la [guía de base de datos](BASE_DE_DATOS.md). Aplicar únicamente migraciones integradas en `main`. Hacer copia antes de cada migración.
5. Con los resultados revisados, publicar desde el equipo autorizado, repetir la carga y comprobar recuentos, tamaño y acceso de lectura. Subir los archivos a S3 desde el navegador y cotejar una copia descargada con el manifiesto. Mantener las copias semanales.

Prevención y respuesta siguen en diseño. La recurrencia de este visor no sustituye la serie de IberFire que usará prevención.
