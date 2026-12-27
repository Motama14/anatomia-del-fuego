"""Figuras vectoriales autocontenidas. Los valores proceden de las tablas CSV."""
from html import escape
from math import ceil

from .comun import CFG, GRAFICAS

TINTA, TENUE, REJILLA = "#172f3d", "#516976", "#d9e3e7"
COLORES = {"todos": "#00776e", "snpp": "#be4a20"}


def numero(n):
    return f"{int(n):,}".replace(",", ".")


def decimal(n):
    return f"{float(n):.2f}".replace(".", ",")


def texto(x, y, contenido, tam=15, color=TINTA, ancla="start", peso=400):
    return (f'<text x="{x}" y="{y}" text-anchor="{ancla}" fill="{color}" '
            f'font-size="{tam}" font-weight="{peso}">{escape(str(contenido))}</text>')


def figura(nombre, titulo, descripcion, alto, elementos):
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 {alto}" '
        'font-family="Segoe UI, Arial, sans-serif" role="img" aria-labelledby="tit desc">',
        f'<title id="tit">{escape(titulo)}</title><desc id="desc">{escape(descripcion)}</desc>',
        '<rect width="100%" height="100%" rx="10" fill="#ffffff"/>',
        texto(32, 43, titulo, 25, peso=700), texto(32, 71, descripcion, 15, TENUE)]
    for x, (serie, etiqueta) in zip((745, 910), (("todos", "Todos"), ("snpp", "S-NPP"))):
        svg += [f'<circle cx="{x}" cy="35" r="6" fill="{COLORES[serie]}"/>',
                texto(x+15, 41, etiqueta, 16, peso=600)]
    GRAFICAS.mkdir(parents=True, exist_ok=True)
    (GRAFICAS / nombre).write_text("\n".join(svg + elementos + ["</svg>"]), encoding="utf-8")


def cobertura(datos):
    elementos = []
    for i, (fuente, titulo) in enumerate((("effis", "EFFIS   ·   2016–2025"),
                                          ("esfire30", "ESFire30   ·   2012–2023"),
                                          ("egif", "EGIF   ·   2012–2022"))):
        y = 116 + 295*i
        elementos += [texto(32, y, titulo, 18, peso=700), texto(1004, y, "Detectados / casos", 14, TENUE, "end")]
        for pct in range(0, 101, 20):
            x = 225 + 5.2*pct
            altura = 351 if fuente == "egif" else 235
            elementos += [f'<path d="M{x},{y+18}v{altura}" stroke="{REJILLA}"/>',
                          texto(x, y, f"{pct} %", 13, TENUE, "middle")]
        tramos = [("5-<30", "5 a <30 ha"), ("30-<100", "30 a <100 ha"),
                  ("100-500", "100 a 500 ha"), (">500", "Más de 500 ha")]
        if fuente == "egif":
            tramos = [("<1", "Menos de 1 ha"), ("1-<5", "1 a <5 ha")] + tramos
        for j, (tam, etiqueta) in enumerate(tramos):
            centro = y + 49 + j*58
            elementos.append(texto(32, centro+5, etiqueta, 16))
            for serie, dy in (("todos", -10), ("snpp", 10)):
                fila = datos[fuente, serie, tam]
                pos, bajo, alto = [225 + 5.2*float(fila[k]) for k in
                                   ("cobertura_pct", "ic95_inf_pct", "ic95_sup_pct")]
                h, color = centro + dy, COLORES[serie]
                leyenda = numero(fila["aciertos"]) + " / " + numero(fila["casos"])
                elementos += [f'<path d="M{bajo},{h}H{alto} M{bajo},{h-5}v10 M{alto},{h-5}v10" '
                              f'stroke="{color}" stroke-width="2.3"/>',
                              f'<circle cx="{pos}" cy="{h}" r="4.3" fill="{color}"/>',
                              texto(853, h+5, decimal(fila["cobertura_pct"])+" %", 15, color, "end", 600),
                              texto(1004, h+5, leyenda, 14, TENUE, "end")]
    figura("cobertura.svg", "Cobertura según la superficie quemada",
           "Modelo ajustado  ·  Intervalos de Wilson del 95 %  ·  Primer año parcial en cada fuente  ·  Sin 2026",
           1097, elementos)


def evolucion(filas):
    datos = {(f["anio"], f["serie"]): f["grupos"] for f in filas if f["modelo"] == "ajustado"}
    anios = sorted({a for a, _ in datos})
    paso = ceil(max(datos.values()) / 5000) * 1000
    ancho = 930 / len(anios)
    elementos = []
    for j in range(6):
        y = 378 - 53*j
        elementos += [f'<path d="M82,{y}H1012" stroke="{REJILLA}"/>',
                      texto(68, y+5, numero(j*paso), 14, TENUE, "end")]
    for j, a in enumerate(anios):
        x = 82 + (j+.5)*ancho
        parcial = a in (anios[0], CFG["provisional"])
        if parcial:
            elementos.append(f'<rect x="{x-ancho/2}" y="98" width="{ancho}" height="308" fill="#de9500" opacity=".11"/>')
        elementos.append(texto(x, 399, a, 14, TINTA, "middle"))
        for serie, dx in (("todos", -19), ("snpp", 2)):
            n = datos[a, serie]
            h = 53*n/paso
            elementos.append(f'<rect x="{x+dx}" y="{378-h}" width="17" height="{h}" rx="2" '
                             f'fill="{COLORES[serie]}"><title>{a} · {serie} · {numero(n)}</title></rect>')
    elementos.append(texto(32, 444, "2012 comienza el 20 de enero. 2026 es provisional y llega al 2 de noviembre.", 15, TENUE))
    figura("series.svg", "Grupos por año de inicio",
           "Modelo ajustado  ·  Incluye los focos aislados  ·  La serie S-NPP se agrupa de forma independiente",
           466, elementos)
