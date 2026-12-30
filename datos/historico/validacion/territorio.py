"""Relaciones espaciales de los focos del lote, en orden de lectura."""
import csv
from collections import Counter, defaultdict

import numpy as np
import shapely as geo

from datos.comun import municipios
from .comun import RESULTADOS, guardar, leer_focos

FOCOS = RESULTADOS / "municipios_focos.csv"


def localizar(puntos, recintos, codigos):
    """Distancia en EPSG:25830. Un punto de frontera no se cuenta dos veces."""
    arbol = geo.STRtree(recintos)
    geo.prepare(recintos)
    i, j = arbol.query(puntos)
    dentro = geo.covers(recintos[j], puntos[i])
    elegidos = {}
    for foco, muni in zip(i[dentro], j[dentro]):
        codigo = codigos[muni]
        if foco not in elegidos or codigo < elegidos[foco][0]:
            elegidos[foco] = (codigo, False)
    fuera = np.array([k for k in range(len(puntos)) if k not in elegidos], dtype=int)
    if len(fuera):
        (i, j), dist = arbol.query_nearest(puntos[fuera], max_distance=1000, return_distance=True)
        for k, muni, d in zip(i, j, dist):
            foco, codigo = fuera[k], codigos[muni]
            if d < 1000 and (foco not in elegidos or codigo < elegidos[foco][0]):
                elegidos[foco] = (codigo, True)
    return [elegidos.get(k, ("", False)) for k in range(len(puntos))]


def preparar():
    codigos, recintos, nombres = [], [], {}
    for codigo, nombre, _, provincia, _, wkb in municipios.leer():
        codigos.append(codigo)
        nombres[codigo] = nombre, provincia
        recintos.append(municipios.proyectar(geo.from_wkb(wkb)))
    print("Cruzando", len(codigos), "municipios con los focos", flush=True)
    focos = [f for f, _ in leer_focos()]
    puntos = geo.points([(f.x, f.y) for f in focos])
    asignados = localizar(puntos, np.array(recintos), codigos)
    guardar(FOCOS, (dict(longitud=f.lon, latitud=f.lat, codigo_ine=c, proximidad=int(cerca),
                          municipio=nombres.get(c, ("", ""))[0], provincia=nombres.get(c, ("", ""))[1])
                    for f, (c, cerca) in zip(focos, asignados)))
    print(len(asignados), "focos,", sum(not c for c, _ in asignados), "sin asignar,",
          sum(cerca for _, cerca in asignados), "por proximidad")


def relacionar(eventos, ids):
    totales, cercanos = defaultdict(Counter), defaultdict(Counter)
    nombres, representativos = {}, {}
    posiciones = {e["id"]: (e["longitud"], e["latitud"]) for e in eventos}
    with FOCOS.open(encoding="utf-8") as f:
        n = 0
        for n, r in enumerate(csv.DictReader(f), 1):
            ident, c = ids[n - 1], r["codigo_ine"]
            if not ident or not c:
                continue
            nombres[c] = r["municipio"], r["provincia"]
            totales[ident][c] += 1
            cercanos[ident][c] += int(r["proximidad"])
            if posiciones[ident] == (float(r["longitud"]), float(r["latitud"])):
                representativos[ident] = c
        if n != len(ids):
            raise ValueError("Número de focos distinto en el cruce municipal")
    for e in eventos:
        ident = e["id"]
        cuenta = totales[ident]
        principal = min(cuenta, key=lambda c: (-cuenta[c], c != representativos.get(ident), c), default=None)
        municipio, provincia = nombres.get(principal, (None, None))
        e.update(codigoMunicipioPrincipal=principal, municipioPrincipal=municipio, provinciaPrincipal=provincia,
                 provincias=sorted({c[:2] for c in cuenta}), focosPorProximidad=sum(cercanos[ident].values()))
        for c, n in sorted(cuenta.items()):
            yield dict(incendio_id=ident, codigo_ine=c, num_focos=n, principal=c == principal,
                       por_proximidad=cercanos[ident][c])


if __name__ == "__main__":
    preparar()
