"""Carga transaccional sobre las tablas creadas por Flyway."""
import csv
import hashlib
import os
from pathlib import Path

import psycopg


def copiar(cursor, lote, archivo, tabla, columnas, indice_lon):
    # La geometría procede del punto observado, nunca de un área inferida.
    with archivo.open(encoding="utf-8", newline="") as datos:
        filas = csv.reader(datos)
        next(filas)
        with cursor.copy(f"COPY {tabla} (lote_id, {columnas}) FROM STDIN") as copia:
            for fila in filas:
                lon, lat = fila[indice_lon:indice_lon + 2]
                fila[indice_lon:indice_lon + 2] = [f"SRID=4326;POINT({lon} {lat})"]
                copia.write_row([lote, *(valor or None for valor in fila)])


def cargar(carpeta):
    huella = hashlib.sha256()
    for nombre in ("incendios.csv", "focos.csv", "resumen.json"):
        with (carpeta / nombre).open("rb") as datos:
            for bloque in iter(lambda: datos.read(1024 * 1024), b""):
                huella.update(bloque)
    with psycopg.connect(host=os.getenv("POSTGRES_HOST", "localhost"),
                         port=os.getenv("POSTGRES_PORT", "5432"),
                         dbname=os.getenv("POSTGRES_DB", "fuego"),
                         user=os.getenv("POSTGRES_USER", "fuego"),
                         password=os.environ["POSTGRES_PASSWORD"]) as conexion:
        with conexion.cursor() as cursor:
            cursor.execute("LOCK TABLE lote_historico IN SHARE ROW EXCLUSIVE MODE")
            cursor.execute("SELECT id FROM lote_historico WHERE huella = %s", (huella.hexdigest(),))
            previo = cursor.fetchone()
            if previo:
                lote = previo[0]
            else:
                resumen = (carpeta / "resumen.json").read_text(encoding="utf-8")
                cursor.execute("INSERT INTO lote_historico (huella,resumen) VALUES (%s,%s) RETURNING id",
                               (huella.hexdigest(), resumen))
                lote = cursor.fetchone()[0]
                copiar(cursor, lote, carpeta / "incendios.csv", "incendio_historico",
                       "id,inicio,fin,geometria,fuente_principal,num_focos,snpp,noaa20,"
                       "noaa21,coincidencias,nrt,frp_max_mw,estado", 3)
                copiar(cursor, lote, carpeta / "focos.csv", "foco",
                       "incendio_id,observacion,satelite,geometria,frp_mw,confianza,tipo,nrt,rol", 3)
            cursor.execute("UPDATE lote_historico SET activo = false WHERE activo")
            cursor.execute("UPDATE lote_historico SET activo = true WHERE id = %s", (lote,))
    print(f"Lote {lote} activo en PostGIS")


if __name__ == "__main__":
    cargar(Path(__file__).resolve().parents[1] / "salida")
