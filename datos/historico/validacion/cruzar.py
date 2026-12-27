"""Distancia y fecha deben cumplirse en la misma observación VIIRS."""
from collections import defaultdict
from datetime import timedelta

import numpy as np
import shapely as geo

from ..agrupacion import agrupar
from ..exportar import ficha
from .comun import CFG, DIA, dia, meses


def evaluable(ref, disponibles):
    # Exigimos disponibilidad durante todo el intervalo nominal, no el margen.
    return ref.completa and all(ref.inicio + timedelta(days=d) in disponibles
               for d in range((ref.fin - ref.inicio).days + 1))


def buscar(focos, referencias, config):
    puntos = geo.points([(f.x, f.y) for f in focos])
    arbol = geo.STRtree(puntos)
    dias = np.array([dia(f).toordinal() for f in focos])
    mes = np.array([meses(dia(f)) for f in focos])
    salida = {}
    for r in referencias:
        p = config[r.fuente]
        indices = arbol.query(r.geom, predicate="dwithin", distance=p["metros"])
        if not len(indices):
            continue
        if r.precision == "mes":
            fechas, desplazamiento = mes[indices], p["desplazamiento_meses"]
            inicio, fin = meses(r.inicio) - p["meses"], meses(r.fin) + p["meses"]
        else:
            fechas, desplazamiento = dias[indices], p["desplazamiento_dias"]
            inicio = r.inicio.toordinal() - p["dias"]
            fin = r.fin.toordinal() + p["dias"]
        for signo in (0, -1, 1):
            t = fechas + signo * desplazamiento
            candidatos = indices[(t >= inicio) & (t <= fin)]
            if len(candidatos):
                with np.errstate(invalid="ignore"):
                    distancias = geo.distance(puntos[candidatos], r.geom)
                if not np.isfinite(distancias).all():
                    raise ValueError(f"Distancia no finita en {r.clave}")
                salida[r.clave, signo] = list(zip(candidatos.tolist(), distancias.tolist()))
    return salida


def cruzar(parejas, asignacion, config):
    cruces = {}
    for (clave, signo), candidatos in parejas.items():
        radio = config[clave.split(":")[0]]["metros"]
        por_incendio = {}
        for i, distancia in candidatos:
            identificador = asignacion[i]
            if identificador is not None and distancia < radio:
                por_incendio[identificador] = min(distancia, por_incendio.get(identificador, float("inf")))
        if por_incendio:
            cruces[clave, signo] = por_incendio
    return cruces


def reagrupar(focos, parametros, serie):
    indices = [i for i, f in enumerate(focos) if serie == "todos" or f.satelite == "S-NPP"]
    seleccion = [focos[i] for i in indices]
    grupos, apoyos = agrupar(seleccion, parametros)
    asignacion = [None] * len(focos)
    eventos = []
    for grupo in grupos:
        e = ficha(seleccion, grupo, apoyos)
        eventos.append(e)
        for j in grupo:
            asignacion[indices[j]] = e["id"]
    if parametros.get("minimo", 2) == 1:
        for i in indices:
            if asignacion[i] is None:
                e = ficha(focos, [i], set())
                e["estado"] = "posible_quema"
                eventos.append(e)
                asignacion[i] = e["id"]
    return eventos, asignacion


def asignar_estado(evento, evidencia, suelo=None, fija=False):
    if evidencia:
        return "confirmado"
    if fija or suelo == "industrial":
        return "descartado"
    if suelo == "agricola" or evento["numFocos"] == 1:
        return "posible_quema"
    return "probable"


def clasificar(eventos, cruces, suelos=None):
    por_id = defaultdict(dict)
    for (clave, signo), distancias in cruces.items():
        if signo:
            continue
        fuente = clave.split(":")[0]
        for ident, d in distancias.items():
            fuentes = por_id[ident]
            fuentes[fuente] = min(d, fuentes.get(fuente, float("inf")))
    for e in eventos:
        fuentes = por_id[e["id"]]
        suelo = (suelos or {}).get(e["id"], "no_disponible")
        e["estado"] = asignar_estado(e, fuentes, suelo)
        e["suelo"] = suelo
        e["fuentesConfirmacion"] = sorted(fuentes)
        e["distanciaMinM"] = round(min(fuentes.values()), 2) if fuentes else None
