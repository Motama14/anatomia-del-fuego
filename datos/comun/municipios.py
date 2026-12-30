"""Normalización de los recintos IGN. El directorio de descargas es de solo lectura."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter

import numpy as np
import psycopg
import shapely as geo
from shapely.geometry import shape

from datos.historico.lectura import PROYECCION
from .base import RAIZ, configuracion
from .descargar_ign import CARPETA

SALIDA = RAIZ / "datos/salida"
ARCHIVO = SALIDA / "municipios.csv.gz"
RESUMEN = SALIDA / "municipios.json"
PROVINCIAS = {f"{i:02}" for i in range(1, 51)} - {"35", "38"}


def proyectar(g):
    def transformar(puntos):
        return np.column_stack(PROYECCION.transform(puntos[:, 0], puntos[:, 1]))
    return geo.transform(g, transformar)


def geometria_valida(g):
    if not g.is_valid:
        partes = list(geo.get_parts(geo.make_valid(g)))
        poligonos = [p for parte in partes for p in geo.get_parts(parte) if p.geom_type == "Polygon"]
        g = geo.MultiPolygon(poligonos)
    if g.geom_type != "MultiPolygon" or not g.is_valid or g.is_empty:
        raise ValueError("Recinto no válido")
    return g


def unidades(nivel, inventario):
    for item in inventario:
        if not item["archivo"].startswith(nivel):
            continue
        datos = gzip.decompress((CARPETA / item["archivo"]).read_bytes())
        if hashlib.sha256(datos).hexdigest() != item["sha256"]:
            raise ValueError("No coincide la huella de " + item["archivo"])
        yield from json.loads(datos)["features"]


def preparar():
    inventario = json.loads((CARPETA / "inventario.json").read_bytes())
    provincias = {f["properties"]["nationalcode"][4:6]: f["properties"]["nameunit"]
                  for f in unidades("3rdOrder", inventario)}
    especiales, omitidos, vistos, reparados = [], Counter(), set(), []
    SALIDA.mkdir(exist_ok=True, parents=True)
    temporal = ARCHIVO.with_suffix(".tmp")
    with gzip.open(temporal, "wt", encoding="utf-8", newline="", compresslevel=2) as f:
        out = csv.writer(f)
        out.writerow(["codigo_ine", "nombre", "codigo_provincia", "provincia", "superficie_ha", "wkb"])
        for unidad in unidades("4thOrder", inventario):
            p = unidad["properties"]
            nacional = p["nationalcode"]
            codigo, nombre = nacional[-5:], p["nameunit"]
            provincia = codigo[:2]
            # Los códigos especiales 53 y 54 identifican comuneros y otros territorios.
            if provincia in {"53", "54"} or p["nationallevelname"] != "Municipio":
                especiales.append([nacional, nombre])
                continue
            if provincia in {"35", "38", "51", "52"}:
                omitidos[provincia] += 1
                continue
            if (nacional[4:6] != provincia or provincia not in PROVINCIAS or codigo in vistos
                    or not codigo.isdigit() or not nombre):
                raise ValueError("Unidad inesperada " + nacional)
            vistos.add(codigo)
            g = geo.force_2d(shape(unidad["geometry"]))
            if not g.is_valid:
                reparados.append(codigo)
            g = geometria_valida(g)
            out.writerow([codigo, nombre, provincia, provincias[provincia], proyectar(g).area / 10000, g.wkb_hex])
            if len(vistos) % 1000 == 0:
                print(len(vistos), "recintos", flush=True)
    if {c[:2] for c in vistos} != PROVINCIAS:
        raise ValueError("Faltan provincias")
    temporal.replace(ARCHIVO)
    resumen = dict(fecha=inventario[0]["fecha"], municipios=len(vistos), provincias=len(PROVINCIAS),
                   excluidos=omitidos, sin_municipio=especiales, reparados=reparados,
                   sha256_ign=hashlib.sha256((CARPETA / "inventario.json").read_bytes()).hexdigest())
    RESUMEN.write_text(json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
    print(len(vistos), "municipios,", len(especiales), "territorios aparte,", len(reparados), "reparados.")


def leer():
    csv.field_size_limit(100_000_000)
    with gzip.open(ARCHIVO, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            yield r["codigo_ine"], r["nombre"], r["codigo_provincia"], r["provincia"], float(r["superficie_ha"]), bytes.fromhex(r["wkb"])


def cargar():
    with psycopg.connect(**configuracion()) as db, db.cursor() as c:
        c.execute("LOCK TABLE municipio IN SHARE ROW EXCLUSIVE MODE")
        c.executemany("""
            INSERT INTO municipio(codigo_ine,nombre,codigo_provincia,provincia,superficie_ha,geometria)
            VALUES (%s,%s,%s,%s,%s,ST_GeomFromWKB(%s,4326))
            ON CONFLICT(codigo_ine) DO UPDATE SET nombre=excluded.nombre, provincia=excluded.provincia,
              superficie_ha=excluded.superficie_ha, geometria=excluded.geometria,
              superficie_forestal_ha=CASE WHEN municipio.geometria = excluded.geometria
                  THEN municipio.superficie_forestal_ha END
            WHERE (municipio.nombre,municipio.provincia,municipio.geometria,municipio.superficie_ha)
                  IS DISTINCT FROM (excluded.nombre,excluded.provincia,excluded.geometria,excluded.superficie_ha)
        """, leer())
        c.execute("""SELECT count(*), count(DISTINCT codigo_ine), count(DISTINCT codigo_provincia),
                     bool_and(ST_IsValid(geometria)) FROM municipio""")
        n = json.loads(RESUMEN.read_bytes())["municipios"]
        if c.fetchone() != (n, n, 48, True):
            raise ValueError("Los recintos no coinciden con la entrega IGN")
    print(n, "municipios en PostGIS")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cargar", action="store_true")
    if p.parse_args().cargar:
        cargar()
    else:
        preparar()
