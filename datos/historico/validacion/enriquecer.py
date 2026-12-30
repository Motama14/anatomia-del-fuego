"""Añade evidencias y territorios a las cuatro series sin recalibrar ni reagrupar."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from tempfile import TemporaryDirectory
from pathlib import Path

from datos.comun.copias import sha256
from datos.comun.municipios import RESUMEN
from ..exportar import guardar_json
from . import asignaciones, territorio
from .comun import DOC, RESULTADOS, TABLAS, guardar
from .cruzar import clasificar


def referencias():
    csv.field_size_limit(100_000_000)
    with (RESULTADOS / "referencias.csv").open(encoding="utf-8") as f:
        return {r["clave"]: dict(fuente=r["fuente"], referencia=r["id_original"], ha=float(r["superficie_ha"]))
                for r in csv.DictReader(f)}


def evidencias(nombre, refs):
    cruces, areas = defaultdict(dict), defaultdict(list)
    with (RESULTADOS / f"cruces_{nombre}.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["desplazamiento"] != "0":
                continue
            clave, ident = r["referencia"], r["incendio_id"]
            cruces[clave, 0][ident] = float(r["distancia_m"])
            areas[ident].append(refs[clave])
    return cruces, areas


def cobertura():
    with (DOC / "cobertura.csv").open(encoding="utf-8") as f:
        valores = {r["modelo"]: (int(r["aciertos"]), int(r["casos"])) for r in csv.DictReader(f)
                   if r["serie"] == "todos" and r["fuente"] == "effis" and r["provisional"] == "False"
                   and r["escala"] == "global" and r["tramo_ha"] == "mas_de_30"}
    if valores != {"original": (2202, 2781), "ajustado": (2313, 2781)}:
        raise ValueError("Ha cambiado la cobertura del lote")
    return sha256(DOC / "cobertura.csv")


def enriquecer(corine=False, base_validacion=RESULTADOS):
    base = cobertura()
    if base_validacion != RESULTADOS:
        for archivo in ("control.json", "parametros_congelados.json", "referencias.csv",
                        *(f"cruces_{n}.csv" for n in asignaciones.SERIES)):
            if sha256(base_validacion / archivo) != sha256(RESULTADOS / archivo):
                raise ValueError(f"La copia pertenece a otra validación. Revisa {archivo}")
    referencias_ha = referencias()
    cambios, resumen, provincias = [], {}, []
    origen = dict(focos=sha256(territorio.FOCOS), municipios=sha256(RESUMEN), cobertura=base)
    if corine:
        from .suelos import cargar, por_grupo
        clases, origen["corine"] = cargar()
    with TemporaryDirectory(dir=RESULTADOS) as carpeta:
        tmp = Path(carpeta)
        for nombre in asignaciones.SERIES:
            ids = asignaciones.leer(nombre)
            eventos = json.loads((base_validacion / (nombre + ".json")).read_bytes())
            asignaciones.verificar(eventos, None, ids)
            antes = Counter(e["estado"] for e in eventos)
            cruces, areas = evidencias(nombre, referencias_ha)
            if corine:
                # El CSV de cruces tiene cuatro decimales. La distancia publicada se
                # redondeó desde el valor completo, así que no la redondeamos otra vez.
                evidencias_previas = [(e["fuentesConfirmacion"], e["distanciaMinM"]) for e in eventos]
                clasificar(eventos, cruces, por_grupo(eventos, ids, clases))
                for e, (fuentes, distancia) in zip(eventos, evidencias_previas):
                    if fuentes != e["fuentesConfirmacion"]:
                        raise ValueError("Han cambiado las fuentes de confirmación")
                    e["distanciaMinM"] = distancia
            for e in eventos:
                e["superficies"] = areas.get(e["id"], [])
                if bool(e["superficies"]) != (e["estado"] == "confirmado"):
                    raise ValueError("La evidencia y el estado han dejado de coincidir")
            guardar(tmp / f"municipios_{nombre}.csv", territorio.relacionar(eventos, ids))
            despues = Counter(e["estado"] for e in eventos)
            for estado in ("confirmado", "probable", "posible_quema", "descartado"):
                cambios.append(dict(serie=nombre, estado=estado, antes=antes[estado], despues=despues[estado]))
            sin_suelo = sum(e["suelo"] == "no_disponible" for e in eventos)
            if corine and sin_suelo * 100 >= len(eventos):
                raise ValueError(f"{nombre} supera el umbral de falta de suelo. Revisa las capas.")
            principal = Counter((e["codigoMunicipioPrincipal"] or "")[:2] for e in eventos)
            for prov, n in sorted(principal.items()):
                provincias.append(dict(serie=nombre, provincia=prov or "sin_asignar", grupos=n))
            if sum(principal.values()) != len(eventos):
                raise ValueError("El reparto provincial no cuadra")
            resumen[nombre] = dict(total=len(eventos), sin_asignar=principal[""], sin_suelo=sin_suelo)
            print(nombre, resumen[nombre], flush=True)
            guardar_json(tmp / (nombre + ".json"), eventos)
        if cobertura() != base:
            raise ValueError("Ha cambiado la cobertura")
        guardar_json(tmp / "territorio.json", dict(origen=origen, series=resumen), True)
        for f in tmp.iterdir():
            f.replace(RESULTADOS / f.name)
    guardar(TABLAS / "provincias.csv", provincias)
    guardar(TABLAS / "estados_antes_despues.csv", cambios)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--corine", action="store_true")
    parser.add_argument("--base-validacion", type=Path, default=RESULTADOS,
                        help="Copia previa al cruce territorial para comparar los estados")
    args = parser.parse_args()
    enriquecer(args.corine, args.base_validacion)
