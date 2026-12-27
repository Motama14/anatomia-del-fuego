"""Distingue días sin detecciones en los CSV y cortes publicados por la NASA."""
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from math import floor

from ..lectura import PROYECCION, SATELITES
from .comun import CFG, DIA, FUENTES, PARAM, RAIZ, TABLAS, desde_iso, guardar


def calendario():
    oficial = defaultdict(set)
    datos = json.loads((FUENTES / "sin_datos.json").read_bytes())
    if not datos["success"]:
        raise ValueError("No se pudo leer el calendario de FIRMS")
    for tr in datos["html"].split("</tr>"):
        celdas = re.findall(r"<td>(.*?)</td>", tr)
        for j, producto in [(0, "SP"), (2, "NRT")]:
            if len(celdas) <= j or not celdas[j] or "VIIRS" not in celdas[j+1]:
                continue
            sat = celdas[j+1].split(" (")[0].replace("Suomi NPP", "S-NPP")
            oficial[sat, producto].add(desde_iso(celdas[j]))
    return oficial


def diagnosticar():
    campos, dias, fechas = [], Counter(), defaultdict(list)
    celdas = defaultdict(set)
    fijas = Counter()
    lado = PARAM["celda_persistencia_m"]
    for ruta in sorted((RAIZ / "datos/VIIRS").rglob("fire_*.csv")):
        con_focos = Counter()
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            lector = csv.DictReader(archivo)
            for fila in lector:
                sat = SATELITES[fila["satellite"]]
                producto = "NRT" if "NRT" in fila["version"] else "SP"
                dia = desde_iso(fila["acq_date"])
                momento = str(dia) + "T" + fila["acq_time"].zfill(4) + "Z"
                con_focos[momento] += 1
                dias[sat, producto, dia] += 1
                if float(fila["latitude"]) < CFG["latitud_minima"] or fila["confidence"] == "l":
                    continue
                x, y = PROYECCION.transform(float(fila["longitude"]), float(fila["latitude"]))
                celda = (dia.year, floor(x/lado), floor(y/lado))
                celdas[celda].add(dia)
                fijas[celda] += fila.get("type") == "2"
        campos.append(dict(archivo=ruta.name, satelite=sat, producto=producto,
                           primero=min(con_focos), ultimo=max(con_focos), filas=sum(con_focos.values()),
                           campos="|".join(lector.fieldnames)))
        fechas[sat, producto] = [desde_iso(min(con_focos)), desde_iso(max(con_focos))]
    guardar(TABLAS / "archivos.csv", campos)
    oficiales, ausencias = calendario(), []
    disponibles = defaultdict(set)
    for (sat, prod), (inicio, fin) in sorted(fechas.items()):
        d = inicio
        while d <= fin:
            falta = d in oficiales[sat, prod]
            if not dias[sat, prod, d] or falta:
                ausencias.append(dict(satelite=sat, producto=prod, fecha=d, filas=dias[sat, prod, d],
                                      falta_oficial=falta))
            if not falta:
                disponibles["todos"].add(d)
                if sat == "S-NPP":
                    disponibles["snpp"].add(d)
            d += DIA
    guardar(TABLAS / "dias_sin_datos.csv", ausencias)
    top = []
    por_anio = defaultdict(list)
    for (a, x, y), dias_activos in celdas.items():
        por_anio[a].append((len(dias_activos), x, y))
    for a in sorted(por_anio):
        for n, x, y in sorted(por_anio[a], reverse=True)[:50]:
            lon, lat = PROYECCION.transform((x+.5)*lado, (y+.5)*lado, direction="INVERSE")
            top.append(dict(anio=a, dias=n, longitud=round(lon, 6), latitud=round(lat, 6),
                            focos_tipo_2=fijas[a, x, y]))
    guardar(TABLAS / "lugares_actividad.csv", top)
    return disponibles, campos, ausencias
