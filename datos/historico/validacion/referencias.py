"""Carga de las entregas realmente inspeccionadas de EFFIS y ESFire30."""
import calendar
import hashlib
import io
import re
import zipfile
from collections import Counter
from datetime import date
from typing import NamedTuple

import numpy as np
import shapefile
import shapely as geo
from pyproj import CRS
from shapely.geometry import shape

from .comun import CFG, FUENTES, PROYECCION, desde_iso


class Referencia(NamedTuple):
    fuente: str
    original: str
    inicio: date
    fin: date
    ha: float
    geom: object
    precision: str = "dia"
    completa: bool = True

    @property
    def clave(self):
        return self.fuente + ":" + self.original


def proyectar(xy):
    return np.column_stack(PROYECCION.transform(xy[:, 0], xy[:, 1]))


def leer_zip(archivo, nombre, epsg):
    crs = CRS.from_wkt(archivo.read(nombre + ".prj").decode())
    if crs.to_epsg() != epsg:
        raise ValueError(f"{nombre} declara {crs.name}, se esperaba EPSG:{epsg}")
    return shapefile.Reader(**{ext: io.BytesIO(archivo.read(nombre + "." + ext))
                              for ext in ("dbf", "shx", "shp")})


def effis(stats):
    with zipfile.ZipFile(FUENTES / "effis.zip") as z:
        with leer_zip(z, "effis_layer/modis.ba.poly", 4326) as lector:
            for r in lector.iterRecords(fields=["id", "COUNTRY", "FIREDATE", "FINALDATE", "AREA_HA"]):
                if r.COUNTRY != "ES":
                    continue
                stats["espana"] += 1
                inicio = desde_iso(r.FIREDATE)
                if not r.FINALDATE:
                    stats["sin_fin"] += 1
                fin = desde_iso(r.FINALDATE) if r.FINALDATE else inicio
                poligono = shape(lector.shape(r.oid).__geo_interface__)
                if poligono.representative_point().y < CFG["latitud_minima"]:
                    stats["fuera_ambito"] += 1
                    continue
                yield Referencia("effis", r.id, inicio, fin, float(r.AREA_HA),
                                 geo.transform(poligono, proyectar))


def esfire30(stats):
    with zipfile.ZipFile(FUENTES / "esfire30.zip") as z:
        for archivo in sorted(z.namelist()):
            nombre = re.fullmatch(r"MODIS_date/burned_areas_(\d{4})_MODIS\.shp", archivo)
            if not nombre:
                continue
            anio = int(nombre[1])
            with leer_zip(z, archivo[:-4], 25830) as lector:
                stats["archivos"] += 1
                if anio < CFG["periodos"][0][0]:
                    stats["previas"] += len(lector)
                    continue
                for item in lector.iterShapeRecords():
                    r = item.record
                    # MODIS contiene la datación corregida. Date es la fecha sin corregir.
                    if len(r.MODIS) != 6 or int(r.MODIS[4:]) != anio % 100:
                        raise ValueError(f"Fecha MODIS inesperada en {archivo}, ID {r.ID}")
                    mes = int(r.MODIS[2:4])
                    inicio = date(anio, mes, 1)
                    fin = date(anio, mes, calendar.monthrange(anio, mes)[1])
                    yield Referencia("esfire30", f"{anio}-{r.ID}", inicio, fin,
                                     float(r.area_ha), shape(item.shape.__geo_interface__), "mes")


def normalizar(registros, stats):
    vistos, ids = set(), set()
    for r in registros:
        stats["leidas"] += 1
        g = r.geom
        if not g.is_valid:
            stats["reparadas"] += 1
            g = geo.make_valid(g)
            if g.geom_type == "GeometryCollection":
                g = geo.union_all([parte for parte in g.geoms if parte.geom_type.endswith("Polygon")])
        if g.is_empty or not g.is_valid or (r.fuente != "egif" and g.area <= 0):
            stats["invalidas"] += 1
            continue
        if r.fin < r.inicio or r.ha < 0:
            raise ValueError(f"Intervalo o superficie incorrecta en {r.clave}")
        # Los partes pueden compartir coordenadas y día aunque difieran en hora.
        # En EGIF la unidad es el número de parte. En las capas de perímetros
        # también se eliminan polígonos idénticos con las mismas fechas.
        firma = r.clave if r.fuente == "egif" else (
            r.fuente, r.inicio, r.fin, hashlib.sha256(g.normalize().wkb).digest())
        if r.clave in ids or firma in vistos:
            stats["duplicadas"] += 1
            continue
        vistos.add(firma)
        ids.add(r.clave)
        stats["admitidas"] += 1
        yield r._replace(geom=g)


def cargar():
    from .egif import egif
    stats = {"effis": Counter(), "esfire30": Counter(), "egif": Counter()}
    refs = []
    for nombre, lector in (("effis", effis), ("esfire30", esfire30), ("egif", egif)):
        refs.extend(normalizar(lector(stats[nombre]), stats[nombre]))
    return refs, stats
