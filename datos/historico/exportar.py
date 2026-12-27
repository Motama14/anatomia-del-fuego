"""Productos derivados para análisis, mapa y carga en PostGIS."""
import csv
import json
from collections import Counter, defaultdict
from datetime import timezone
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")
CAMPOS = ("id", "inicio", "fin", "longitud", "latitud", "fuentePrincipal",
          "numFocos", "snpp", "noaa20", "noaa21", "coincidencias", "nrt",
          "frpMaxMw", "estado")
CAMPOS_FOCOS = ("incendioId", "observacion", "satelite", "longitud", "latitud",
                 "frpMw", "confianza", "tipo", "nrt", "rol")


def iso(fecha):
    return fecha.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def ficha(focos, indices, coincidencias):
    puntos = [focos[i] for i in indices]
    cuenta = Counter(f.satelite for f in puntos)
    principales = [f for f in puntos if f.satelite == "S-NPP"]
    referencia = principales or puntos
    ancla = max(referencia, key=lambda f: f.frp)
    identificador = str(uuid5(NAMESPACE_URL, "firms:" + repr(referencia[0].clave)))
    return dict(id=identificador, inicio=iso(puntos[0].fecha), fin=iso(puntos[-1].fecha),
                longitud=ancla.lon, latitud=ancla.lat, fuentePrincipal=ancla.satelite,
                numFocos=len(puntos), snpp=cuenta["S-NPP"], noaa20=cuenta["NOAA-20"],
                noaa21=cuenta["NOAA-21"], coincidencias=sum(i in coincidencias for i in indices),
                nrt=sum(f.nrt for f in puntos), frpMaxMw=max(f.frp for f in puntos),
                estado="probable")


def guardar_json(ruta, objeto, formato=False):
    with ruta.open("w", encoding="utf-8") as salida:
        json.dump(objeto, salida, ensure_ascii=False, allow_nan=False,
                  indent=2 if formato else None, separators=None if formato else (",", ":"))


def exportar(destino, focos, grupos, coincidencias, config, archivos, bajas):
    destino.mkdir(parents=True, exist_ok=True)
    fichas, asignacion = [], {}
    anual = defaultdict(Counter)
    for indices in grupos:
        evento = ficha(focos, indices, coincidencias)
        fichas.append(evento)
        anio = focos[indices[0]].fecha.astimezone(MADRID).year
        anual[anio]["total"] += 1
        if not evento["snpp"]:
            anual[anio]["soloNoaa"] += 1
        elif evento["coincidencias"]:
            anual[anio]["snppConApoyo"] += 1
        else:
            anual[anio]["soloSnpp"] += 1
        for i in indices:
            if focos[i].satelite == "S-NPP":
                rol = "principal"
            elif i in coincidencias:
                rol = "apoyo"
            else:
                rol = "relleno"
            asignacion[i] = evento["id"], rol

    with (destino / "focos.csv").open("w", newline="", encoding="utf-8") as salida:
        tabla = csv.writer(salida)
        tabla.writerow(CAMPOS_FOCOS)
        for i, f in enumerate(focos):
            identificador, rol = asignacion.get(i, (None, "aislado"))
            tabla.writerow((identificador, iso(f.fecha), f.satelite, f.lon, f.lat,
                            f.frp, f.confianza, f.tipo, f.nrt, rol))

    with (destino / "incendios.csv").open("w", newline="", encoding="utf-8") as salida:
        tabla = csv.DictWriter(salida, fieldnames=CAMPOS)
        tabla.writeheader()
        tabla.writerows(fichas)
    guardar_json(destino / "incendios.json", fichas)
    guardar_json(destino / "incendios.geojson", {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "id": e["id"], "properties": e,
                      "geometry": {"type": "Point", "coordinates": [e["longitud"], e["latitud"]]}}
                     for e in fichas]
    })

    totales = sum(anual.values(), Counter())
    resumen = {
        "archivos": archivos, "parametros": config,
        "filas": sum(a["filas"] for a in archivos), "descartados": dict(bajas),
        "focosValidos": len(focos), "focosPorSatelite": dict(Counter(f.satelite for f in focos)),
        "focosAislados": len(focos) - len(asignacion), "focosAgrupados": len(asignacion),
        "incendiosProbables": len(fichas), "soloSnpp": totales["soloSnpp"],
        "snppConApoyo": totales["snppConApoyo"], "soloNoaa": totales["soloNoaa"],
        "porAnio": [{"anio": anio, **{c: v[c] for c in ("total", "soloSnpp", "snppConApoyo", "soloNoaa")}}
                    for anio, v in sorted(anual.items())],
    }
    guardar_json(destino / "resumen.json", resumen, formato=True)
    return resumen
