"""Partes de incendio forestal. El ZIP de EGIF contiene otros ZIP con XML."""
import io
import math
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from datetime import datetime, timezone

from pyproj import Transformer
from shapely.geometry import Point

from ..exportar import MADRID
from .comun import CFG, FUENTES, PROYECCION, TABLAS, guardar
from .referencias import Referencia

PROVINCIAS = set(range(1, 51)) - {35, 38}
UTM = {h: Transformer.from_crs(4326, 25800+h, always_xy=True) for h in (29, 30, 31)}


def partes():
    with zipfile.ZipFile(FUENTES / CFG["archivo_egif"]) as z:
        for nombre in sorted(z.namelist()):
            if not nombre.lower().endswith(".zip"):
                continue
            with zipfile.ZipFile(io.BytesIO(z.read(nombre))) as sub:
                for xml in sub.namelist():
                    if not xml.lower().endswith(".xml"):
                        continue
                    with sub.open(xml) as entrada:
                        for _, nodo in ET.iterparse(entrada):
                            if nodo.tag == "Pif":
                                yield nodo
                                nodo.clear()


def fecha(valor):
    t = datetime.fromisoformat(valor)
    if t.tzinfo is None:
        t = t.replace(tzinfo=MADRID)
    return t.astimezone(timezone.utc).date()


def punto(p):
    # Comprobación numérica independiente del código interno de datum.
    lon, lat = float(p.findtext("longitud")), float(p.findtext("latitud"))
    huso = int(p.findtext("huso"))
    if not (-9.6 <= lon <= 4.5 and CFG["latitud_minima"] <= lat <= 43.9 and huso in UTM):
        raise ValueError("Fuera de ámbito o sin huso")
    x, y = UTM[huso].transform(lon, lat)
    if math.hypot(float(p.findtext("x"))-x, float(p.findtext("y"))-y) >= 2:
        raise ValueError("Las coordenadas geográficas y UTM no concuerdan")
    return Point(*PROYECCION.transform(lon, lat))


def egif(stats):
    validos, totales = defaultdict(list), defaultdict(int)
    for r in partes():
        stats["partes"] += 1
        p = r.find("pif_localizacion")
        provincia = int(p.findtext("idprovincia"))
        if provincia not in PROVINCIAS:
            stats["fuera_ambito"] += 1
            continue
        anio = int(r.findtext("pif_comun/anio"))
        clave = anio, provincia
        totales[clave] += 1
        try:
            geom = punto(p)
        except (TypeError, ValueError):
            stats["sin_coordenadas_verificables"] += 1
            continue
        stats["datum_" + (p.findtext("iddatum") or "ausente")] += 1
        t = r.find("pif_tiempos")
        fin = t.findtext("extinguido")
        if not fin:
            stats["sin_fin"] += 1
        inicio = fecha(t.findtext("deteccion"))
        hasta = fecha(fin) if fin else inicio
        if hasta < inicio:
            stats["fechas_invalidas"] += 1
            continue
        area = [r.findtext("pif_perdidas/" + k) for k in ("superficiearboladatotal", "superficienoarboladatotal")]
        if not any(area):
            stats["sin_superficie"] += 1
            continue
        ha = sum(float(v or 0) for v in area)
        validos[clave].append(Referencia("egif", r.findtext("numeroparte"), inicio, hasta, ha, geom))
    if not totales:
        raise ValueError("El XML no contiene partes EGIF utilizables")
    filas = []
    for anio in sorted({a for a, _ in totales}):
        completo = all((anio, p) in totales for p in PROVINCIAS)
        for provincia in sorted(PROVINCIAS):
            clave = anio, provincia
            regs = validos[clave]
            incluir = completo and len(regs) == totales[clave]
            filas.append(dict(anio=anio, provincia=provincia, partes=totales[clave], utilizables=len(regs),
                              anio_completo=completo, incluir_en_cobertura=incluir))
            for r in regs:
                yield r._replace(completa=incluir)
    guardar(TABLAS / "egif_provincias.csv", filas)
