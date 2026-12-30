from collections import Counter, defaultdict
from math import sqrt

from .comun import CFG, periodo


def wilson(aciertos, casos):
    if not casos:
        return None, None
    z = 1.959963984540054
    p = aciertos / casos
    centro = p + z*z / (2*casos)
    semiancho = z * sqrt(p*(1-p)/casos + z*z/(4*casos*casos))
    div = 1 + z*z/casos
    return max(0, (centro-semiancho)/div), min(1, (centro+semiancho)/div)


def tramo(r):
    if r.ha < 1:
        return "<1"
    if r.ha < 5:
        return "1-<5"
    if r.ha < 30:
        return "5-<30"
    if r.ha < 100:
        return "30-<100"
    if r.ha <= 500:
        return "100-500"
    return ">500"


def medir(referencias, cruces):
    n = len(referencias)
    aciertos, partidos, atras, adelante = 0, 0, 0, 0
    por_grupo = Counter()
    for r in referencias:
        enlaces = cruces.get((r.clave, 0), {})
        aciertos += bool(enlaces)
        partidos += len(enlaces) > 1
        por_grupo.update(enlaces.keys())
        atras += bool(cruces.get((r.clave, -1)))
        adelante += bool(cruces.get((r.clave, 1)))
    fusionados = sum(v > 1 for v in por_grupo.values())
    inferior, superior = wilson(aciertos, n)
    return dict(casos=n, aciertos=aciertos,
                cobertura_pct=round(100*aciertos/n, 4) if n else None,
                ic95_inf_pct=round(100*inferior, 4) if n else None,
                ic95_sup_pct=round(100*superior, 4) if n else None,
                menos=atras, mas=adelante,
                azar_pct=round(50*(atras+adelante)/n, 4) if n else None,
                partidos=partidos, grupos_detectados=len(por_grupo), fusionados=fusionados,
                fusionados_pct=round(100*fusionados/len(por_grupo), 4) if por_grupo else None,
                poco_fiable=n < 30)


def desglosar(refs, cruces, modelo, serie):
    celdas = defaultdict(list)
    for r in refs:
        a = r.inicio.year
        provisional = a == CFG["provisional"]
        # La fila del periodo 2024-2026 se desdobla para no sumar el año provisional.
        for escala, etiqueta in (("periodo", periodo(a)), ("anio", str(a)), ("global", "total")):
            for tam in (tramo(r), "todos", "mas_de_30" if r.ha > 30 else None):
                if tam:
                    celdas[r.fuente, escala, etiqueta, provisional, tam].append(r)
    for (fuente, escala, etiqueta, prov, tam), grupo in sorted(celdas.items()):
        yield dict(modelo=modelo, serie=serie, fuente=fuente, escala=escala, periodo=etiqueta,
                   provisional=prov, tramo_ha=tam, **medir(grupo, cruces))
