"""Calibración acotada al año de ajuste y al sensor de referencia EFFIS."""
import json
from itertools import product

from .comun import CFG, PARAM, RESULTADOS, TABLAS, guardar, leer_focos
from .cruzar import buscar, cruzar, evaluable, reagrupar
from .metricas import medir


def ajustar(referencias, dias):
    anio = CFG["ajuste"]
    if anio in CFG["comprobacion"] or anio != 2022:
        raise ValueError("La calibración está limitada a 2022")
    refs = [r for r in referencias if r.fuente == "effis" and r.inicio.year == anio
            and r.fin.year == anio and evaluable(r, dias)]
    if not refs:
        raise ValueError("Sin EFFIS evaluable en 2022")
    focos = [f for f, _ in leer_focos(anio)]
    barrido = CFG["barrido"]
    cfg = CFG["fuentes"]["effis"]
    candidatos = buscar(focos, refs, {"effis": dict(cfg, metros=max(barrido["effis_m"]))})
    filas = []
    for radio, horas in product(barrido["radio_m"], barrido["ventana_h"]):
        _, grupos = reagrupar(focos, dict(radio_m=radio, ventana_h=horas), "todos")
        con_aislados = [v if v else str(i) for i, v in enumerate(grupos)]
        for minimo, margen in product(barrido["minimo"], barrido["effis_m"]):
            ids = con_aislados if minimo == 1 else grupos
            cruces = cruzar(candidatos, ids, {"effis": dict(cfg, metros=margen)})
            datos = medir(refs, cruces)
            filas.append(dict(radio_m=radio, ventana_h=horas, minimo=minimo, effis_m=margen,
                              grupos=len(set(ids) - {None}), **datos))
    base = next(f for f in filas if (f["radio_m"], f["ventana_h"], f["minimo"], f["effis_m"]) ==
                (PARAM["radio_m"], PARAM["ventana_h"], 2, cfg["metros"]))
    for f in filas:
        f["admisible"] = all(f[k] <= base[k]+barrido["tolerancia_pp"]
                             for k in ("azar_pct", "fusionados_pct"))
    elegida = max((f for f in filas if f["admisible"]),
                  key=lambda f: (f["aciertos"], -f["partidos"], -f["fusionados"], -f["azar_pct"],
                                 -abs(f["radio_m"]-1500), -abs(f["ventana_h"]-48)))
    for f in filas:
        f["elegida"] = f is elegida
    guardar(TABLAS / "ajuste_2022.csv", filas)
    parametros = {k: elegida[k] for k in ("radio_m", "ventana_h", "minimo", "effis_m")}
    ruta = RESULTADOS / "parametros_congelados.json"
    if ruta.exists() and json.loads(ruta.read_bytes()) != parametros:
        raise ValueError("El barrido no reproduce los parámetros congelados. Revisa las fuentes.")
    ruta.write_text(json.dumps(parametros, indent=2), encoding="utf-8")
    return parametros
