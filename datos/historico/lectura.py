"""Normalización y depuración de las descargas de archivo y NRT de FIRMS."""
import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from math import floor, isfinite
from typing import NamedTuple, Optional

from pyproj import Transformer

SATELITES = {"SNPP": "S-NPP", "N20": "NOAA-20", "N21": "NOAA-21"}
PROYECCION = Transformer.from_crs(4326, 25830, always_xy=True)
EPOCA = datetime(1970, 1, 1, tzinfo=timezone.utc)
REQUERIDOS = {"satellite", "latitude", "longitude", "acq_date", "acq_time",
              "confidence", "frp", "version"}


class Foco(NamedTuple):
    minuto: int
    satelite: str
    lon: float
    lat: float
    x: float
    y: float
    frp: float
    confianza: str
    tipo: Optional[int]
    nrt: bool

    @property
    def fecha(self):
        return EPOCA + timedelta(minutes=self.minuto)

    @property
    def clave(self):
        return self.minuto, self.satelite, self.lon, self.lat


@lru_cache(maxsize=16384)
def tiempo(dia, hora):
    fecha = date.fromisoformat(dia)
    if not hora.isdigit() or len(hora) > 4:
        raise ValueError(f"Hora inválida: {hora}")
    h, m = divmod(int(hora), 100)
    if h > 23 or m > 59:
        raise ValueError(f"Hora inválida: {hora}")
    return (fecha - EPOCA.date()).days * 1440 + h * 60 + m


def normalizar(fila):
    lon, lat, frp = (float(fila[c]) for c in ("longitude", "latitude", "frp"))
    if not (-180 <= lon <= 180 and -90 <= lat <= 90 and isfinite(frp) and frp >= 0):
        raise ValueError("Coordenadas o FRP fuera de rango")
    minuto = tiempo(fila["acq_date"], fila["acq_time"])
    sat = SATELITES[fila["satellite"]]
    confianza = fila["confidence"].lower()
    tipo = int(fila["type"]) if fila.get("type") else None
    nrt = "NRT" in fila["version"].upper()
    if confianza not in ("h", "n", "l") or tipo not in (0, 1, 2, 3, None):
        raise ValueError("Confianza o tipo VIIRS desconocido")
    if tipo is None and not nrt:
        raise ValueError("Falta type en una observación de archivo")
    x, y = PROYECCION.transform(lon, lat, errcheck=True)
    return Foco(minuto, sat, lon, lat, x, y, frp, confianza, tipo, nrt)


def leer(carpeta, config):
    archivos = sorted(carpeta.rglob("fire_*.csv"))
    if not archivos:
        raise ValueError(f"No hay CSV FIRMS en {carpeta}")
    unicos = {}
    resumen = []
    bajas = Counter()
    for archivo in archivos:
        total = 0
        inicio, fin = None, None
        with archivo.open(encoding="utf-8-sig", newline="") as entrada:
            filas = csv.DictReader(entrada)
            if not REQUERIDOS.issubset(filas.fieldnames or ()):
                raise ValueError(f"Cabecera FIRMS incompleta en {archivo}")
            for fila in filas:
                try:
                    foco = normalizar(fila)
                except (KeyError, ValueError, TypeError, AttributeError) as error:
                    raise ValueError(f"{archivo}:{filas.line_num}: {error}") from error
                total += 1
                dia = fila["acq_date"]
                inicio = min(inicio or dia, dia)
                fin = max(fin or dia, dia)
                previo = unicos.get(foco.clave)
                if previo:
                    bajas["duplicados"] += 1
                    # El archivo revisado siempre prevalece sobre la versión NRT.
                    if not previo.nrt or foco.nrt:
                        continue
                unicos[foco.clave] = foco
        resumen.append(dict(archivo=archivo.relative_to(carpeta).as_posix(),
                            filas=total, desde=inicio, hasta=fin))
    return depurar(unicos.values(), config, bajas), resumen, bajas


def depurar(focos, config, bajas):
    oeste, sur, este, norte = config["limites_canarias"]
    lado = config["celda_persistencia_m"]
    umbral = config["dias_persistencia_anual"]
    dias = defaultdict(set)
    candidatos = []

    for foco in focos:
        if (config["excluir_canarias"] and oeste <= foco.lon <= este
                and sur <= foco.lat <= norte):
            bajas["canarias"] += 1
        elif foco.confianza == "l":
            bajas["confianzaBaja"] += 1
        else:
            celda = (foco.fecha.year, floor(foco.x / lado), floor(foco.y / lado))
            # Las fuentes fijas conocidas también permiten descartar NRT persistente.
            dias[celda].add(foco.minuto // 1440)
            if foco.tipo not in (0, None):
                bajas["tipoNoVegetal"] += 1
            else:
                candidatos.append((foco, celda))
    validos = [f for f, celda in candidatos if len(dias[celda]) < umbral]
    bajas["persistencia"] = len(candidatos) - len(validos)
    return sorted(validos, key=lambda f: f.clave)
