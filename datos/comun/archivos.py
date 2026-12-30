"""Inventario para preparar y comprobar una copia privada. No conecta a S3."""
import argparse
import csv
import json
import shutil
from pathlib import Path, PurePosixPath

from .copias import RAIZ, sha256

EFFIS = "1d92807c4ebb980c39d7ea7a29ce982afd94e9c28ce71e8313dca82a3e4dda61"
DOC = RAIZ / "docs/validacion"
DATOS = RAIZ / "datos"


def archivos():
    grupos = [(DATOS / "VIIRS", "originales/VIIRS"), (DATOS / "descargas", "originales/descargas"),
              (DATOS / "salida", "resultados"), (DOC / "revisiones", "revisiones/revisiones")]
    for carpeta, prefix in grupos:
        if not carpeta.is_dir():
            print("Falta", carpeta.relative_to(RAIZ))
            continue
        for f in sorted(carpeta.rglob("*")):
            if f.is_symlink() or not f.resolve().is_relative_to(carpeta.resolve()):
                raise ValueError("Enlace fuera del inventario")
            if f.is_file() and not f.name.lower().startswith(("iberfire", ".env")) and f.suffix not in {".pem", ".key"}:
                yield f, prefix + "/" + f.relative_to(carpeta).as_posix()
    for nombre in ("muestra_revision.csv", "muestra_doble.csv"):
        yield DOC / nombre, "revisiones/" + nombre


def preparar(copiar=False):
    destino = RAIZ / "copias/s3"
    destino.mkdir(exist_ok=True, parents=True)
    filas = []
    for f, nombre in archivos():
        if not f.is_file() or f.stat().st_size == 0:
            raise ValueError(f"Falta o está vacío {nombre}")
        h = sha256(f)
        if f.name == "effis.zip" and h != EFFIS:
            raise ValueError("La huella de EFFIS no coincide")
        filas.append((nombre, f.stat().st_size, h, f.relative_to(RAIZ).as_posix()))
    rutas = {r[0] for r in filas}
    necesarios = {"originales/descargas/" + n for n in ("effis.zip", "esfire30.zip", "sin_datos.json",
                  "ign-autonomias.geojson", "Xml_20261227_190011.zip", "CLC2012_GPKG.zip", "CLC2018_GPKG.zip",
                  "ign-municipios/inventario.json")}
    ign = DATOS / "descargas/ign-municipios/inventario.json"
    if ign.exists():
        necesarios.update("originales/descargas/ign-municipios/" + p["archivo"] for p in json.loads(ign.read_bytes()))
    necesarios.update("resultados/" + n for n in ("incendios.csv", "incendios.json", "incendios.geojson",
                       "focos.csv", "resumen.json", "visor.html", "validacion/control.json",
                       "validacion/parametros_congelados.json", "validacion/referencias.csv",
                       "municipios.csv.gz", "municipios.json", "validacion/municipios_focos.csv",
                       "validacion/territorio.json", "validacion/asignaciones/control.json"))
    for anio in (2012, 2018):
        necesarios.update(f"resultados/validacion/suelos_{anio}.{ext}" for ext in ("json", "csv"))
    for m in ("original", "ajustado"):
        necesarios.add(f"resultados/validacion/estados_{m}.csv")
        for s in ("todos", "snpp"):
            necesarios.update((f"resultados/validacion/{m}_{s}.json", f"resultados/validacion/cruces_{m}_{s}.csv",
                               f"resultados/validacion/municipios_{m}_{s}.csv",
                               f"resultados/validacion/asignaciones/{m}_{s}.txt"))
    if necesarios - rutas or len([r for r in rutas if r.startswith("originales/VIIRS/") and r.endswith(".csv")]) < 6:
        raise ValueError(f"Revisa los seis CSV y los ficheros que faltan {sorted(necesarios-rutas)}")
    if copiar:
        # Una copia independiente permite subir carpetas sin exponer los originales.
        for nombre, _, h, origen in filas:
            copia = destino / nombre
            if not copia.resolve().is_relative_to(destino.resolve()):
                raise ValueError("La carpeta de destino contiene un enlace externo")
            if copia.exists():
                if sha256(copia) != h:
                    raise ValueError(f"Ya existe una copia diferente de {nombre}. Consérvala aparte.")
                continue
            copia.parent.mkdir(parents=True, exist_ok=True)
            with (RAIZ / origen).open("rb") as fuente, copia.open("xb") as nuevo:
                shutil.copyfileobj(fuente, nuevo, 1024 * 1024)
    with (destino / "inventario.csv").open("w", newline="", encoding="utf-8") as salida:
        tabla = csv.writer(salida)
        tabla.writerow(["ruta_s3", "bytes", "sha256", "origen_local"])
        tabla.writerows(filas)
    with (destino / "SHA256SUMS").open("w", newline="\n", encoding="utf-8") as f:
        for nombre, _, h, _ in filas:
            f.write(f"{h}  {nombre}\n")
    print(len(filas), "archivos,", sum(r[1] for r in filas), "bytes. EFFIS verificado.", destino)
    if copiar:
        verificar(destino, destino / "SHA256SUMS")


def verificar(carpeta, manifiesto):
    raiz = carpeta.resolve()
    errores = []
    vistas = set()
    for linea in manifiesto.read_text(encoding="utf-8").splitlines():
        h, nombre = linea.split("  ", 1)
        ruta = PurePosixPath(nombre)
        f = (raiz / ruta).resolve()
        if (not f.is_relative_to(raiz) or nombre in vistas or not ruta.parts or
                ruta.parts[0] not in {"originales", "resultados", "revisiones"}):
            raise ValueError("Ruta no válida en el manifiesto")
        vistas.add(nombre)
        if not f.is_file() or sha256(f) != h:
            errores.append(nombre)
    if errores or not vistas:
        raise ValueError(f"Copia vacía o con cambios en {errores}")
    print(len(vistas), "huellas correctas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--verificar", type=Path)
    modo.add_argument("--copiar", action="store_true", help="Prepara las carpetas para el navegador en copias/s3")
    parser.add_argument("--manifiesto", type=Path, default=RAIZ / "copias/s3/SHA256SUMS")
    args = parser.parse_args()
    if args.verificar:
        verificar(args.verificar, args.manifiesto)
    else:
        preparar(args.copiar)
