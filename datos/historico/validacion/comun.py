import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path

from ..lectura import EPOCA, PROYECCION, Foco

BASE = Path(__file__).resolve().parent
RAIZ = BASE.parents[2]
DATOS = RAIZ / "datos"
FUENTES = DATOS / "descargas"
SALIDA = DATOS / "salida"
RESULTADOS = SALIDA / "validacion"
DOC = RAIZ / "docs" / "validacion"
TABLAS = DOC / "tablas"
GRAFICAS = DOC / "graficas"
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
PARAM = (json.loads((SALIDA / "resumen.json").read_bytes())["parametros"]
         if (SALIDA / "resumen.json").exists() else json.loads((BASE.parent / "config.json").read_bytes()))
DIA = timedelta(days=1)


def guardar(ruta, filas, campos=None):
    iterador = iter(filas)
    primera = next(iterador, None)
    if primera is None and not campos:
        raise ValueError(f"No hay filas en {ruta}")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="", encoding="utf-8") as salida:
        tabla = csv.DictWriter(salida, fieldnames=campos or list(primera))
        tabla.writeheader()
        if primera is not None:
            tabla.writerow(primera)
            tabla.writerows(iterador)


def periodo(anio):
    for a, b in CFG["periodos"]:
        if a <= anio <= b:
            return f"{a}-{b}"
    raise ValueError(anio)


def leer_focos(anio=None):
    """Recupera también los aislados. No reutiliza las etiquetas de grupo."""
    with (SALIDA / "focos.csv").open(encoding="utf-8") as entrada:
        for r in csv.DictReader(entrada):
            if anio and int(r["observacion"][:4]) != anio:
                continue
            lon, lat = float(r["longitud"]), float(r["latitud"])
            if lat < CFG["latitud_minima"]:
                continue
            t = datetime.fromisoformat(r["observacion"].replace("Z", "+00:00"))
            x, y = PROYECCION.transform(lon, lat)
            yield Foco(int((t - EPOCA).total_seconds() // 60), r["satelite"], lon, lat,
                       x, y, float(r["frpMw"]), r["confianza"], int(r["tipo"]) if r["tipo"] else None,
                       r["nrt"] == "True"), r["incendioId"]


def dia(f):
    return EPOCA.date() + timedelta(days=f.minuto // 1440)


def meses(d):
    return 12 * d.year + d.month - 1


def desde_iso(iso):
    return date.fromisoformat(iso[:10])
