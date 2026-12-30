"""Tablas y figuras del informe a partir de los resultados de la ejecución."""
import csv
import json
from collections import Counter, defaultdict
from string import Template

from . import graficas
from .comun import BASE, CFG, DOC, RESULTADOS, SALIDA, TABLAS, guardar
from .graficas import decimal, numero
from .muestra import preparar, revisar

NOMBRES = {"effis": "EFFIS", "esfire30": "ESFire30", "egif": "EGIF"}


def contar(eventos, modelo, serie, anuales, mensuales):
    anual = defaultdict(Counter)
    meses = Counter()
    for e in eventos:
        anio = int(e["inicio"][:4])
        anual[anio]["grupos"] += 1
        anual[anio]["aislados"] += e["numFocos"] == 1
        anual[anio][e["estado"]] += 1
        meses[e["inicio"][:7], e.get("suelo", "no_disponible")] += 1
    for anio, c in sorted(anual.items()):
        anuales.append(dict(modelo=modelo, serie=serie, anio=anio, provisional=anio == CFG["provisional"],
                            grupos=c["grupos"], un_foco=c["aislados"], confirmados=c["confirmado"],
                            probables=c["probable"], posibles_quemas=c["posible_quema"], descartados=c["descartado"]))
    for (mes, suelo), n in sorted(meses.items()):
        mensuales.append(dict(modelo=modelo, serie=serie, mes=mes, suelo=suelo, grupos=n,
                              provisional=int(mes[:4]) == CFG["provisional"]))


def tablas(revisiones):
    anuales, mensuales, filas = [], [], []
    contar(json.loads((SALIDA / "incendios.json").read_bytes()), "sin_recorte", "todos", anuales, mensuales)
    datos = {}
    for modelo in ("original", "ajustado"):
        for serie in ("todos", "snpp"):
            eventos = json.loads((RESULTADOS / f"{modelo}_{serie}.json").read_bytes())
            contar(eventos, modelo, serie, anuales, mensuales)
            c = Counter(e["estado"] for e in eventos)
            totales = (len(eventos), sum(e["numFocos"] == 1 for e in eventos), c["confirmado"],
                       c["probable"], c["posible_quema"], c["descartado"])
            filas.append(f"| {modelo} | {serie} | " + " | ".join(map(numero, totales)) + " |")
            if serie == "todos":
                guardar(RESULTADOS / f"estados_{modelo}.csv", (dict(id=e["id"], estado=e["estado"],
                        fuentes="|".join(e["fuentesConfirmacion"]), distancia_min_m=e["distanciaMinM"])
                        for e in eventos))
                if modelo == "ajustado":
                    datos["individuales"] = numero(sum(e["numFocos"] == 1 and e["estado"] == "confirmado"
                                                        for e in eventos))
                    if revisiones:
                        res = revisar(eventos, *revisiones)
                        inf, sup = map(decimal, res["ic95_aprox_pct"])
                        datos["revision"] = (f'De una muestra de {res["casos"]} casos revisada a mano, '
                            f'el {decimal(res["fiabilidad_pct"])} % eran incendios reales tras ponderar '
                            f'los casos visibles (IC 95 % aproximado de {inf} a {sup} %). '
                            f'No se pudo evaluar el {decimal(res["no_se_ve_pct"])} % ponderado. '
                            f'Los revisores discreparon en {res["desacuerdos"]} de {res["doble"]} casos.')
                    else:
                        preparar(eventos)
                        datos["revision"] = ("La fiabilidad está pendiente de revisión humana. "
                                            "Se han preparado 300 casos, 50 de ellos para doble revisión.")
    guardar(TABLAS / "anual.csv", anuales)
    guardar(TABLAS / "mes_suelo.csv", mensuales)
    graficas.evolucion(anuales)
    datos["estados"] = "\n".join(filas)
    return datos


def fila(r, etiqueta):
    casos = numero(r["aciertos"]) + " / " + numero(r["casos"])
    intervalo = decimal(r["ic95_inf_pct"]) + "–" + decimal(r["ic95_sup_pct"])
    marca = " *" if r["poco_fiable"] == "True" else ""
    return (f'| {etiqueta} | {casos}{marca} | {decimal(r["cobertura_pct"])} % | {intervalo} % | '
            f'{decimal(r["azar_pct"])} % | {numero(r["partidos"])} | '
            f'{numero(r["fusionados"])} / {numero(r["grupos_detectados"])} |')


def generar(revisiones=None):
    control = json.loads((RESULTADOS / "control.json").read_bytes())
    datos = tablas(revisiones)
    with (DOC / "cobertura.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    globales = [r for r in filas if r["escala"] == "global" and r["provisional"] == "False"]
    ajustadas = {(r["fuente"], r["serie"], r["tramo_ha"]): r for r in globales if r["modelo"] == "ajustado"}
    graficas.cobertura(ajustadas)
    principal = ajustadas["effis", "todos", "mas_de_30"]
    original = next(r for r in globales if r["modelo"] == "original" and r["serie"] == "todos"
                    and r["fuente"] == "effis" and r["tramo_ha"] == "mas_de_30")
    if principal["casos"] != original["casos"]:
        raise ValueError("La comparación requiere las mismas referencias en ambos modelos")
    datos.update(aciertos_base=numero(original["aciertos"]), porcentaje_base=decimal(original["cobertura_pct"]),
                 ganancia=numero(int(principal["aciertos"]) - int(original["aciertos"])),
                 total_original=numero(control["originales"]), fuera=numero(control["excluidos"]),
                 dentro=numero(control["originales"] - control["excluidos"]))
    for tam, prefijo in (("<1", "pequenos"), (">500", "grandes")):
        r = ajustadas["egif", "todos", tam]
        datos[prefijo] = f'{numero(r["aciertos"])} de {numero(r["casos"])} ({decimal(r["cobertura_pct"])} %)'
    datos.update({k: decimal(principal[k]) for k in ("cobertura_pct", "ic95_inf_pct", "ic95_sup_pct", "azar_pct")})
    datos.update({k: numero(principal[k]) for k in ("aciertos", "casos")})
    datos["comparacion"] = "\n".join(fila(r, NOMBRES[r["fuente"]] + " · " + r["modelo"])
        for fuente in NOMBRES for r in globales if r["fuente"] == fuente and r["serie"] == "todos"
        and r["tramo_ha"] == "todos")
    datos["comprobacion"] = "\n".join(fila(r, str(a) + " · " + NOMBRES[r["fuente"]])
        for a in CFG["comprobacion"] for r in filas if r["modelo"] == "ajustado" and r["serie"] == "todos"
        and r["escala"] == "anio" and r["periodo"] == str(a) and r["tramo_ha"] == "todos")
    datos["periodos"] = "\n".join(fila(r, NOMBRES[r["fuente"]] + " · " +
        ("2024–2025" if r["periodo"] == "2024-2026" else r["periodo"]) + " · " + r["serie"])
        for fuente in NOMBRES for r in filas if r["modelo"] == "ajustado" and r["escala"] == "periodo"
        and r["provisional"] == "False" and r["tramo_ha"] == "todos" and r["fuente"] == fuente)
    datos["provisional"] = next(fila(r, "EFFIS · 2026") for r in filas if r["modelo"] == "ajustado"
        and r["serie"] == "todos" and r["escala"] == "anio" and r["periodo"] == str(CFG["provisional"])
        and r["tramo_ha"] == "todos")
    datos["huellas"] = "\n".join(f"| {nombre} | `{sha}` |" for nombre, sha in control["fuentes"].items())
    datos["territorio"] = "La ejecución no incluye resultados de suelo ni de municipios."
    territorio = RESULTADOS / "territorio.json"
    if territorio.exists():
        detalle = json.loads(territorio.read_bytes())
        origen = detalle["origen"]
        lineas = [
            "Los recintos municipales proceden del [IGN](https://api-features.ign.es/collections/administrativeunit). "
            "Se asigna cada foco al municipio que lo contiene, o al más cercano a menos de 1 km. "
            "El municipio con más focos es el principal. En un empate se prefiere el del punto representativo. "
            "El [reparto provincial](tablas/provincias.csv) cuenta solo la provincia principal. "
            "El filtro del visor admite todas las provincias del grupo.",
        ]
        if "corine" in origen:
            lineas.append("Se utiliza [CORINE Land Cover de Copernicus, distribuido por el CNIG]"
                "(https://centrodedescargas.cnig.es/CentroDescargas/corine-land-cover). "
                "Se elige la edición de 2012 para grupos iniciados hasta 2017 y la de 2018 desde ese año. "
                "Cada foco toma el uso de mayor superficie en un radio de 190 m. En el grupo votan los focos con datos. "
                "El empate da mixto. La [comparación de estados](tablas/estados_antes_despues.csv) conserva "
                "los confirmados y muestra el efecto de añadir suelo. No cambia la cobertura.")
            for anio, metadatos in origen["corine"].items():
                datos["huellas"] += f"\n| CLC{anio}_GPKG.zip | `{metadatos['zip']}` |"
        lineas.append("| Serie | Grupos | Sin municipio | Sin suelo | Sin suelo (%) |\n"
                      "| --- | ---: | ---: | ---: | ---: |")
        for nombre, r in detalle["series"].items():
            linea = (f"| {nombre} | {numero(r['total'])} | {numero(r['sin_asignar'])} | "
                     f"{numero(r['sin_suelo'])} | {decimal(100*r['sin_suelo']/r['total'])} |")
            lineas[-1] += "\n" + linea
        datos["territorio"] = "\n\n".join(lineas)
        mun = json.loads((SALIDA / "municipios.json").read_bytes())
        datos["huellas"] += f"\n| Inventario de recintos IGN, {mun['fecha'][:10]} | `{mun['sha256_ign']}` |"
    for fuente, estadisticas in control["referencias"].items():
        datos[fuente] = numero(estadisticas["admitidas"])
    plantilla = Template((BASE / "informe.md.in").read_text(encoding="utf-8"))
    (DOC / "informe.md").write_text(plantilla.substitute(datos), encoding="utf-8")
    print("Informe disponible en", DOC / "informe.md")
