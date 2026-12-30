"""Orquestación del análisis. Solo se escribe en las salidas de validación."""
import csv
import hashlib
import json
from collections import Counter

from ..exportar import guardar_json
from .ajustar import ajustar
from .comun import CFG, DOC, FUENTES, PARAM, RESULTADOS, SALIDA, guardar, leer_focos
from .cruzar import buscar, clasificar, cruzar, evaluable, reagrupar
from .diagnostico import diagnosticar
from .metricas import desglosar
from .referencias import cargar


def huella():
    h = hashlib.sha256()
    for nombre in ("incendios.csv", "focos.csv", "resumen.json"):
        with (SALIDA / nombre).open("rb") as entrada:
            for bloque in iter(lambda: entrada.read(1024*1024), b""):
                h.update(bloque)
    return h.hexdigest()


def ejecutar():
    if (RESULTADOS / "territorio.json").exists():
        raise ValueError("El lote ya tiene cruces territoriales. Usa --solo-informe para conservar las "
                         "asignaciones o guarda una copia completa antes de preparar otro lote.")
    for carpeta in DOC, RESULTADOS:
        carpeta.mkdir(exist_ok=True, parents=True)
    dias, archivos, _ = diagnosticar()
    refs, stats = cargar()
    congelado = RESULTADOS / "parametros_congelados.json"
    parametros = json.loads(congelado.read_bytes()) if congelado.exists() else ajustar(refs, dias["todos"])
    print("Parámetros fijados con 2022", parametros, flush=True)
    focos, ids = map(list, zip(*leer_focos()))
    originales = json.loads((SALIDA / "incendios.json").read_bytes())
    original = [e for e in originales if e["latitud"] >= CFG["latitud_minima"]]
    if set(ids)-{""} != {e["id"] for e in original}:
        raise ValueError("El lote de focos no corresponde al catálogo que se va a evaluar")
    ids = [i or None for i in ids]
    fuera = [dict(e, enAmbito=False) for e in originales if e["latitud"] < CFG["latitud_minima"]]
    guardar_json(RESULTADOS / "fuera_ambito.json", fuera)
    config = CFG["fuentes"]
    ajustada = dict(config, effis=dict(config["effis"], metros=parametros["effis_m"]))
    maxima = dict(config, effis=dict(config["effis"], metros=max(config["effis"]["metros"],
                                                                  parametros["effis_m"])))
    print("Buscando candidatos por foco y fecha", flush=True)
    parejas = buscar(focos, refs, maxima)
    mediciones, elegibilidad = [], {}
    for serie in ("todos", "snpp"):
        elegibles = [r for r in refs if evaluable(r, dias[serie])]
        elegibilidad[serie] = {r.clave for r in elegibles}
        for modelo in ("original", "ajustado"):
            if modelo == "original" and serie == "todos":
                eventos, grupos = original, ids
            else:
                print("Agrupando", modelo, serie, flush=True)
                eventos, grupos = reagrupar(focos, parametros if modelo == "ajustado" else PARAM, serie)
            nombre = modelo + "_" + serie
            cruces = cruzar(parejas, grupos, ajustada if modelo == "ajustado" else config)
            clasificar(eventos, cruces)
            mediciones.extend(desglosar(elegibles, cruces, modelo, serie))
            guardar_json(RESULTADOS / (nombre + ".json"), eventos)
            guardar(RESULTADOS / ("cruces_" + nombre + ".csv"),
                    (dict(referencia=k, desplazamiento=desp, incendio_id=i, distancia_m=round(d, 4))
                     for (k, desp), grupos_ref in sorted(cruces.items()) for i, d in sorted(grupos_ref.items())))
            print(nombre, len(eventos), Counter(e["estado"] for e in eventos), flush=True)
    guardar(DOC / "cobertura.csv", mediciones)
    guardar(RESULTADOS / "referencias.csv",
            (dict(clave=r.clave, fuente=r.fuente, id_original=r.original, inicio=r.inicio, fin=r.fin,
                  precision_fecha=r.precision, superficie_ha=r.ha, todos=r.clave in elegibilidad["todos"],
                  snpp=r.clave in elegibilidad["snpp"], geometria="SRID=25830;" + r.geom.wkt)
             for r in refs))
    guardar_json(RESULTADOS / "control.json", dict(huella=huella(), referencias=stats,
                 originales=len(originales), excluidos=len(fuera), parametros=parametros,
                 archivos=archivos, dias={s:len(d) for s,d in dias.items()},
                 fuentes={k:hashlib.sha256((FUENTES/k).read_bytes()).hexdigest()
                          for k in ("effis.zip","esfire30.zip","sin_datos.json",CFG["archivo_egif"])}), True)
