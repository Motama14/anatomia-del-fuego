"""Descarga paginada de los recintos oficiales, sin sobrescribir páginas existentes."""
import gzip
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

CARPETA = Path(__file__).resolve().parents[1] / "descargas/ign-municipios"
URL = "https://api-features.ign.es/collections/administrativeunit/items"
NIVEL = "https://inspire.ec.europa.eu/codelist/AdministrativeHierarchyLevel/"


def pagina(nivel, offset, limite):
    ruta = CARPETA / f"{nivel}-{offset:05d}.json.gz"
    url = URL + "?" + urlencode(dict(nationallevel=NIVEL + nivel, limit=limite, offset=offset, f="json"))
    if ruta.exists():
        datos = gzip.decompress(ruta.read_bytes())
        lote = json.loads(datos)
    else:
        for intento in range(4):
            try:
                with urlopen(url, timeout=160) as respuesta:
                    datos = respuesta.read()
                lote = json.loads(datos)
                if not lote.get("features") or not lote.get("numberMatched"):
                    raise ValueError("Página incompleta del IGN")
                break
            except (OSError, ValueError):
                if intento == 3:
                    raise
                time.sleep(2 ** intento)
        with ruta.open("xb") as f:
            f.write(gzip.compress(datos, compresslevel=3, mtime=0))
    return lote, dict(archivo=ruta.name, url=url, fecha=lote["timeStamp"],
                      sha256=hashlib.sha256(datos).hexdigest())


def descargar():
    CARPETA.mkdir(exist_ok=True, parents=True)
    inventario = []
    for nivel, limite in (("4thOrder", 300), ("3rdOrder", 30)):
        total, offset = None, 0
        while total is None or offset < total:
            lote, info = pagina(nivel, offset, limite)
            if total is not None and total != lote["numberMatched"]:
                raise ValueError("El catálogo del IGN ha cambiado durante la descarga")
            total = lote["numberMatched"]
            offset += len(lote["features"])
            inventario.append(info)
            print(nivel, offset, "/", total, flush=True)
        if offset != total:
            raise ValueError("Paginación inconsistente")
    ruta = CARPETA / "inventario.json"
    if ruta.exists() and json.loads(ruta.read_bytes()) != inventario:
        raise ValueError("El inventario anterior difiere de las páginas locales")
    if not ruta.exists():
        ruta.write_text(json.dumps(inventario, indent=2), encoding="utf-8")


if __name__ == "__main__":
    descargar()
