"""Mayoría por área en un círculo VIIRS y por focos en cada grupo ya validado."""
import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict

import numpy as np
import psycopg
import shapely as geo

from datos.comun.base import configuracion
from datos.comun.copias import sha256
from .asignaciones import SERIES, leer, control
from .comun import BASE, FUENTES, RAIZ, RESULTADOS, guardar, leer_focos

CONFIG = BASE / "corine.json"
REGLAS = json.loads(CONFIG.read_bytes())
RADIO = REGLAS["radio_m"]
CLASES = list(REGLAS["clases"]) + ["otro"]
CODIGOS = {c: k for k, lista in REGLAS["clases"].items() for c in lista}


def edicion(inicio):
    return 2012 if int(inicio[:4]) < 2018 else 2018


def mayoria(cuenta):
    if not cuenta:
        return "no_disponible"
    mayor = max(cuenta.values())
    ganan = [k for k, v in cuenta.items() if v == mayor]
    return ganan[0] if len(ganan) == 1 else "mixto"


def por_grupo(eventos, ids, clases):
    ediciones = {e["id"]: edicion(e["inicio"]) for e in eventos}
    votos = defaultdict(Counter)
    for i, ident in enumerate(ids):
        if ident:
            clase = clases[ediciones[ident]][i]
            if clase != "no_disponible":
                votos[ident][clase] += 1
    return {i: mayoria(votos[i]) for i in ediciones}


def wkb(blob):
    # La cabecera GeoPackage incluye una envolvente opcional de 0, 4, 6 u 8 dobles.
    if blob[:2] != b"GP":
        raise ValueError("Cabecera GeoPackage inválida")
    return blob[8 + (0, 32, 48, 48, 64)[(blob[3] >> 1) & 7]:]


def sumar(poligonos, clases, arbol, puntos, circulos, acumulado):
    # Recorta los polígonos complejos por bloques de focos. El margen conserva
    # íntegro cada círculo, incluso si su centro está en el borde del bloque.
    ii, jj = arbol.query(poligonos)
    if not len(ii):
        return
    grandes = geo.get_num_coordinates(poligonos) > 1600
    simples = ~grandes[ii]
    if simples.any():
        i, j = ii[simples], jj[simples]
        try:
            cortes = geo.intersection(poligonos[i], circulos[j])
        except geo.errors.GEOSException:
            cortes = geo.intersection(geo.make_valid(poligonos[i]), circulos[j])
        np.add.at(acumulado, (j, clases[i]), geo.area(cortes))
    for k in np.unique(ii[~simples]):
        g = poligonos[k]
        if not g.is_valid:
            g = geo.make_valid(g)
        geo.prepare(g)
        j = jj[ii == k]
        j = j[geo.intersects(g, circulos[j])]
        if not len(j):
            continue
        interiores = geo.covers(g, circulos[j])
        acumulado[j[interiores], clases[k]] += circulos[0].area
        parciales = j[~interiores]
        bloques = defaultdict(list)
        for index in parciales:
            bloques[tuple(puntos[index] // 4000)].append(index)
        for (x, y), indices in bloques.items():
            margen = RADIO + 1
            recorte = geo.clip_by_rect(g, x*4000-margen, y*4000-margen,
                                       (x+1)*4000+margen, (y+1)*4000+margen)
            if not recorte.is_valid:
                recorte = geo.make_valid(recorte)
            acumulado[indices, clases[k]] += geo.area(geo.intersection(recorte, circulos[indices]))


def poligonos(lote, conexiones):
    formas = [wkb(r[1]) for r in lote]
    curvas = [i for i, b in enumerate(formas) if int.from_bytes(b[1:5], "little" if b[0] else "big") in (10, 12)]
    if curvas:
        # Los MultiSurface del IGN incluyen arcos. Shapely 2.0 solo lee geometrías lineales.
        conf = configuracion()
        if conf["host"] not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("La linealización de CORINE requiere PostGIS local")
        if not conexiones:
            conexiones.append(psycopg.connect(**conf, autocommit=True))
        for i in curvas:
            formas[i] = bytes(conexiones[0].execute(
                "SELECT ST_AsBinary(ST_CurveToLine(ST_GeomFromWKB(%s,25830),32))", (formas[i],)
            ).fetchone()[0])
    return geo.from_wkb(formas)


def calcular(db, anio, puntos, conexiones):
    tabla = f"CLC{anio % 100}_ES"
    info = db.execute("SELECT srs_id FROM gpkg_geometry_columns WHERE table_name=?", (tabla,)).fetchone()
    if info != (25830,):
        raise ValueError("Se necesita la edición española CLC en EPSG:25830")
    areas = np.zeros((len(puntos), len(CLASES)))
    circulos = geo.buffer(geo.points(puntos), RADIO, quad_segs=32)
    arbol = geo.STRtree(circulos)
    consulta = db.execute(f"SELECT CODE_{anio % 100},geom FROM {tabla}")
    n = 0
    while True:
        lote = consulta.fetchmany(1000)
        if not lote:
            break
        geometrias = poligonos(lote, conexiones)
        clases = np.array([CLASES.index(CODIGOS.get(int(r[0]), "otro")) for r in lote])
        try:
            sumar(geometrias, clases, arbol, puntos, circulos, areas)
        except geo.errors.GEOSException:
            # No se vuelve a sumar el lote parcialmente procesado.
            raise ValueError(f"Revisa la geometría del lote que empieza en {n}") from None
        n += len(lote)
        if n % 25000 == 0:
            print(anio, n, "polígonos", flush=True)
    return [mayoria({c: round(a, 4) for c, a in zip(CLASES, fila) if a > 0}) for fila in areas]


def preparar(anio):
    ruta = RAIZ / f".work/clc/CLC{anio}_ES.gpkg"
    if not ruta.is_file():
        raise FileNotFoundError(f"Descomprime el GeoPackage español de {anio} en .work/clc/")
    focos = np.array([(f.x, f.y) for f, _ in leer_focos()])
    usar = np.zeros(len(focos), dtype=bool)
    for nombre in SERIES:
        grupos = json.loads((RESULTADOS / (nombre + ".json")).read_bytes())
        validos = {e["id"] for e in grupos if edicion(e["inicio"]) == anio}
        usar |= np.array([i in validos for i in leer(nombre)])
    puntos, inversa = np.unique(focos[usar], axis=0, return_inverse=True)
    print(anio, len(puntos), "posiciones de focos", flush=True)
    db = sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    conexiones = []
    try:
        clases = calcular(db, anio, puntos, conexiones)
    finally:
        db.close()
        for conexion in conexiones:
            conexion.close()
    archivo = RESULTADOS / f"suelos_{anio}.csv"
    guardar(archivo, (dict(foco=int(i), clase=clases[j]) for i, j in zip(np.flatnonzero(usar), inversa.ravel())))
    meta = dict(origen=control(), reglas=sha256(CONFIG), resultado=sha256(archivo),
                zip=sha256(FUENTES / f"CLC{anio}_GPKG.zip"), gpkg=sha256(ruta))
    archivo.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(anio, Counter(clases), flush=True)


def cargar():
    resultados, fuentes = {}, {}
    for anio in (2012, 2018):
        archivo = RESULTADOS / f"suelos_{anio}.csv"
        meta = json.loads(archivo.with_suffix(".json").read_bytes())
        if meta["origen"] != control() or meta["reglas"] != sha256(CONFIG) or meta["resultado"] != sha256(archivo):
            raise ValueError("Ha cambiado el lote, la clasificación o las reglas")
        with archivo.open(encoding="utf-8") as f:
            resultados[anio] = {int(r["foco"]): r["clase"] for r in csv.DictReader(f)}
        fuentes[anio] = meta
    return resultados, fuentes


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("anio", choices=[2012, 2018], type=int)
    preparar(parser.parse_args().anio)
