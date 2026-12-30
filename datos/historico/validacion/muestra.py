"""Muestreo ciego y estimación posterior a la revisión humana."""
import csv
import random
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlencode

from .comun import CFG, DOC, periodo, guardar
from .metricas import wilson

ETIQUETAS = {"incendio", "quema_agricola", "industria", "otro", "no_se_ve"}


def estrato(e):
    anio = int(e["inicio"][:4])
    return (periodo(anio), e.get("suelo", "no_disponible"),
            "uno" if e["numFocos"] == 1 else "varios", anio == CFG["provisional"])


def seleccionar(eventos, n, semilla):
    estratos = defaultdict(list)
    for e in eventos:
        estratos[estrato(e)].append(e)
    if not len(estratos) <= n <= len(eventos):
        raise ValueError("Tamaño de muestra incompatible con la población")
    rng = random.Random(semilla)
    # Asignación proporcional con un mínimo de un caso por estrato no vacío.
    cuotas = {k: 1 for k in sorted(estratos)}
    for _ in range(n - len(cuotas)):
        k = max(cuotas, key=lambda x: n*len(estratos[x])/len(eventos) - cuotas[x])
        cuotas[k] += 1
    muestra, pesos = [], []
    for k, cuota in cuotas.items():
        poblacion = sorted(estratos[k], key=lambda x: x["id"])
        pesos.append(dict(periodo=k[0], suelo=k[1], focos=k[2], provisional=k[3],
                          poblacion=len(poblacion), muestra=cuota, peso=len(poblacion)/cuota))
        for e in rng.sample(poblacion, cuota):
            inicio = e["inicio"][:10]
            parametros = dict(lat=e["latitud"], lng=e["longitud"], zoom=13, date=inicio)
            enlace = "https://browser.dataspace.copernicus.eu/?" + urlencode(parametros)
            muestra.append(dict(id=e["id"], inicio=e["inicio"], fin=e["fin"],
                                longitud=e["longitud"], latitud=e["latitud"], num_focos=e["numFocos"],
                                sensor="Sentinel-2" if inicio >= "2017" else "Landsat",
                                visor=enlace, etiqueta="", revisor="", notas=""))
    rng.shuffle(muestra)
    return muestra, pesos


def preparar(eventos):
    muestra, pesos = seleccionar(eventos, CFG["muestra"], CFG["semilla"])
    segunda = random.Random(CFG["semilla"] + 1).sample(muestra, CFG["doble"])
    for nombre, filas in (("muestra_revision", muestra), ("muestra_doble", segunda)):
        ruta = DOC / (nombre + ".csv")
        if ruta.exists():
            with ruta.open(encoding="utf-8-sig") as f:
                previa = list(csv.DictReader(f))
            if any(r["etiqueta"] or r["revisor"] or r["notas"] for r in previa):
                raise ValueError(f"{ruta} ya tiene revisiones. Consérvalas en revisiones/ antes de regenerar.")
        guardar(ruta, filas)
    guardar(DOC / "estratos.csv", pesos)


def revisar(eventos, principal, doble):
    muestra, pesos = seleccionar(eventos, CFG["muestra"], CFG["semilla"])
    segunda = random.Random(CFG["semilla"] + 1).sample(muestra, CFG["doble"])

    def cargar(ruta, esperada):
        with Path(ruta).open(encoding="utf-8-sig") as archivo:
            filas = list(csv.DictReader(archivo))
        por_id = {r["id"]: r for r in filas}
        if len(filas) != len(esperada) or set(por_id) != {r["id"] for r in esperada}:
            raise ValueError("La revisión no coincide con los identificadores de la muestra")
        if any(r["etiqueta"] not in ETIQUETAS or not r["revisor"].strip() for r in filas):
            raise ValueError("Faltan etiquetas o revisores válidos")
        return por_id

    base, control = cargar(principal, muestra), cargar(doble, segunda)
    if any(base[i]["revisor"].strip().casefold() == control[i]["revisor"].strip().casefold() for i in control):
        raise ValueError("Los casos duplicados requieren dos revisores distintos")
    desacuerdos = sum(base[i]["etiqueta"] != control[i]["etiqueta"] for i in control)
    poblacion = Counter(estrato(e) for e in eventos)
    por_id = {e["id"]: estrato(e) for e in eventos}
    grupos = defaultdict(Counter)
    for i, fila in base.items():
        grupos[por_id[i]][fila["etiqueta"]] += 1
    p, invisibles, suma_pesos2 = 0, 0, 0
    for k, total in poblacion.items():
        n = sum(grupos[k].values())
        visibles = n - grupos[k]["no_se_ve"]
        if not visibles:
            raise ValueError("Hay un estrato sin observaciones visibles")
        peso = total / len(eventos)
        p += peso * grupos[k]["incendio"] / visibles
        invisibles += peso * grupos[k]["no_se_ve"] / n
        suma_pesos2 += peso**2 / visibles
    efectivo = 1 / suma_pesos2
    bajo, alto = wilson(p * efectivo, efectivo)
    return dict(fiabilidad_pct=round(100*p, 2), no_se_ve_pct=round(100*invisibles, 2),
                ic95_aprox_pct=[round(100*bajo, 2), round(100*alto, 2)],
                desacuerdos=desacuerdos, doble=len(control), casos=len(base))
