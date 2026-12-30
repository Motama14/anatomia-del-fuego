"""Publica las cuatro ejecuciones de validación sin sobrescribir el histórico."""
import csv
import hashlib
import json

import psycopg
from datos.comun.base import configuracion
from datos.comun.municipios import RESUMEN
from psycopg.types.json import Jsonb

from .comun import BASE, CFG, DOC, PARAM, RESULTADOS
from .ejecutar import huella


def resumen_archivos(rutas):
    h = hashlib.sha256()
    for ruta in rutas:
        with ruta.open("rb") as archivo:
            for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
                h.update(bloque)
    return h.hexdigest()


def publicar():
    csv.field_size_limit(100_000_000)  # Los perímetros grandes ocupan varios MB en WKT.
    control = json.loads((RESULTADOS / "control.json").read_bytes())
    if huella() != control["huella"]:
        raise ValueError("El lote ha cambiado desde la validación")
    version = resumen_archivos(sorted(BASE.glob("*.py")) + [BASE / "config.json", BASE / "corine.json"])
    ref = RESULTADOS / "referencias.csv"
    conjunto = resumen_archivos([ref])
    territorio = RESULTADOS / "territorio.json"
    if territorio.exists():
        origen = json.loads(territorio.read_bytes())["origen"]
        if origen["municipios"] != resumen_archivos([RESUMEN]):
            raise ValueError("Los recintos han cambiado. Repite el cruce municipal.")
        if origen["focos"] != resumen_archivos([RESULTADOS / "municipios_focos.csv"]):
            raise ValueError("Han cambiado las asignaciones municipales.")
    with psycopg.connect(**configuracion()) as db, db.cursor() as c:
        c.execute("LOCK TABLE ejecucion_validacion IN SHARE ROW EXCLUSIVE MODE")
        c.execute("SELECT id FROM lote_historico WHERE activo AND huella=%s FOR SHARE", (control["huella"],))
        lote = c.fetchone()
        if not lote:
            raise ValueError("Carga antes el mismo histórico con python -m datos.historico.postgis")
        c.execute("SELECT 1 FROM incendio_referencia WHERE conjunto=%s LIMIT 1", (conjunto,))
        if not c.fetchone():
            with ref.open(encoding="utf-8") as entrada, c.copy("COPY incendio_referencia FROM STDIN") as copia:
                filas = csv.reader(entrada)
                next(filas)
                for fila in filas:
                    copia.write_row([conjunto, *fila])
            c.execute("UPDATE incendio_referencia SET geom=ST_MakeValid(geom) "
                      "WHERE conjunto=%s AND NOT ST_IsValid(geom)", (conjunto,))
        for modelo in ("original", "ajustado"):
            for serie in ("todos", "snpp"):
                nombre = modelo + "_" + serie
                fichas = RESULTADOS / (nombre + ".json")
                cruces = RESULTADOS / ("cruces_" + nombre + ".csv")
                metricas = DOC / "cobertura.csv"
                relaciones = RESULTADOS / f"municipios_{nombre}.csv"
                archivos = [fichas, cruces, metricas, RESULTADOS / "control.json"]
                if territorio.exists():
                    archivos.extend([territorio, relaciones, RESUMEN])
                digest = resumen_archivos(archivos)
                clave = ":".join([str(lote[0]), nombre, version, conjunto, digest])
                c.execute("SELECT id FROM ejecucion_validacion WHERE huella=%s", (clave,))
                previa = c.fetchone()
                if previa:
                    eid = previa[0]
                else:
                    config = dict(CFG, agrupacion=control["parametros"] if modelo == "ajustado"
                                  else dict(PARAM, minimo=2), fuentes_sha256=control["fuentes"], conjunto=conjunto)
                    if territorio.exists():
                        config["municipios"] = origen
                    c.execute("INSERT INTO ejecucion_validacion(lote_id,modelo,serie,parametros,version_codigo,huella)"
                              " VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                              (lote[0], modelo, serie, Jsonb(config), version, clave))
                    eid = c.fetchone()[0]
                    with c.copy("COPY incendio_validado FROM STDIN") as copia:
                        for e in json.loads(fichas.read_bytes()):
                            copia.write_row([eid, e["id"], e["estado"], e["fuentesConfirmacion"],
                                             e["distanciaMinM"], Jsonb(e)])
                    if territorio.exists():
                        with relaciones.open(encoding="utf-8") as entrada, c.copy(
                                "COPY incendio_municipio FROM STDIN") as copia:
                            filas = csv.reader(entrada)
                            next(filas)
                            for fila in filas:
                                copia.write_row([eid, *fila])
                        c.execute("""SELECT count(*) FROM incendio_validado v
                            LEFT JOIN incendio_municipio im ON im.ejecucion_id=v.ejecucion_id
                              AND im.incendio_id=v.incendio_id AND im.principal
                            WHERE v.ejecucion_id=%s AND im.codigo_ine IS DISTINCT FROM
                              (v.ficha->>'codigoMunicipioPrincipal')""", (eid,))
                        if c.fetchone()[0]:
                            raise ValueError("El municipio principal no coincide con la ficha")
                    with cruces.open(encoding="utf-8") as entrada, c.copy("COPY coincidencia FROM STDIN") as copia:
                        for r in csv.DictReader(entrada):
                            copia.write_row([eid, conjunto, r["referencia"], r["incendio_id"],
                                             r["desplazamiento"], r["distancia_m"]])
                    with metricas.open(encoding="utf-8") as entrada, c.copy("COPY metrica_validacion FROM STDIN") as copia:
                        for fila in csv.reader(entrada):
                            if fila[:2] == [modelo, serie]:
                                copia.write_row([eid, *(v or None for v in fila[2:])])
                c.execute("UPDATE ejecucion_validacion SET activa=false WHERE lote_id=%s AND modelo=%s "
                          "AND serie=%s AND activa", (lote[0], modelo, serie))
                c.execute("UPDATE ejecucion_validacion SET activa=true WHERE id=%s", (eid,))
                print(nombre, eid, flush=True)


if __name__ == "__main__":
    publicar()
