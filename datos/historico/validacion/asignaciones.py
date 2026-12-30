"""Fija la pertenencia de los focos del lote sin tocar los grupos ni los parámetros."""
import hashlib
import json
from collections import Counter

from .comun import PARAM, RESULTADOS, leer_focos
from .cruzar import reagrupar
from .ejecutar import huella

CARPETA = RESULTADOS / "asignaciones"
SERIES = ("original_todos", "original_snpp", "ajustado_todos", "ajustado_snpp")


def verificar(grupos, calculados, pertenencia):
    cantidades = Counter(i for i in pertenencia if i)
    anteriores = {e["id"]: e for e in grupos}
    if len(anteriores) != len(grupos) or cantidades != {i: e["numFocos"] for i, e in anteriores.items()}:
        raise ValueError("Identificadores o recuentos de focos distintos de los publicados")
    if calculados is not None:
        if len(calculados) != len(anteriores):
            raise ValueError("Número de grupos distinto")
        for grupo in calculados:
            if any(anteriores[grupo["id"]][k] != v for k, v in grupo.items() if k != "estado"):
                raise ValueError("La ficha reconstruida difiere de la original")


def control():
    datos = json.loads((RESULTADOS / "control.json").read_bytes())
    parametros = json.loads((RESULTADOS / "parametros_congelados.json").read_bytes())
    if huella() != datos["huella"] or parametros != datos["parametros"]:
        raise ValueError("Lote o parámetros distintos de los registrados")
    return dict(lote=datos["huella"], parametros=parametros)


def leer(nombre):
    meta = json.loads((CARPETA / "control.json").read_bytes())
    contenido = (CARPETA / (nombre + ".txt")).read_bytes()
    if meta["origen"] != control() or hashlib.sha256(contenido).hexdigest() != meta["archivos"][nombre]:
        raise ValueError("Asignación sin verificar")
    return contenido.decode("ascii").splitlines()


def guardar():
    origen = control()
    CARPETA.mkdir(parents=True, exist_ok=True)
    focos, ids = map(list, zip(*leer_focos()))
    archivos, nuevos = {}, {}
    for nombre in SERIES:
        modelo, serie = nombre.split("_")
        grupos = json.loads((RESULTADOS / (nombre + ".json")).read_bytes())
        ruta = CARPETA / (nombre + ".txt")
        calculados = None
        if ruta.exists():
            if not (CARPETA / "control.json").exists():
                raise ValueError("Hay una reconstrucción incompleta. Revisa las copias antes de repetir.")
            asignacion = leer(nombre)
        elif nombre == "original_todos":
            asignacion = ids
        else:
            params = PARAM if modelo == "original" else origen["parametros"]
            calculados, asignacion = reagrupar(focos, params, serie)
        if len(asignacion) != len(focos):
            raise ValueError("Número de focos distinto")
        verificar(grupos, calculados, asignacion)
        contenido = "".join((i or "") + "\n" for i in asignacion).encode("ascii")
        archivos[nombre] = hashlib.sha256(contenido).hexdigest()
        if not ruta.exists():
            nuevos[ruta] = contenido
        print(nombre, len(grupos), "grupos verificados", flush=True)
    for ruta, contenido in nuevos.items():
        with ruta.open("xb") as f:
            f.write(contenido)
    meta = CARPETA / "control.json"
    if not meta.exists():
        with meta.open("x", encoding="utf-8") as f:
            json.dump(dict(origen=origen, archivos=archivos), f, indent=2)


if __name__ == "__main__":
    guardar()
