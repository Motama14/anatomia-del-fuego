"""ST-DBSCAN con mínimo de dos observaciones y prioridad de S-NPP."""
from collections import defaultdict, deque
from math import floor


class Componentes:
    """Con dos puntos mínimos, cada par vecino constituye un núcleo."""

    def __init__(self, focos):
        self.padre = list(range(len(focos)))
        self.tamano = [1] * len(focos)
        self.principal = [f.satelite == "S-NPP" for f in focos]

    def raiz(self, i):
        while self.padre[i] != i:
            self.padre[i] = self.padre[self.padre[i]]
            i = self.padre[i]
        return i

    def unir(self, i, j, proteger=False):
        a, b = self.raiz(i), self.raiz(j)
        if a == b or (proteger and self.principal[a] and self.principal[b]):
            return
        if self.tamano[a] < self.tamano[b]:
            a, b = b, a
        self.padre[b] = a
        self.tamano[a] += self.tamano[b]
        self.principal[a] |= self.principal[b]


def vecinos(focos, indices, radio, ventana):
    """Una sola visita por pareja, con una ventana móvil e índice espacial."""
    celdas = defaultdict(deque)
    activos = deque()
    radio2 = radio * radio
    for i in indices:
        actual = focos[i]
        while activos and focos[activos[0][0]].minuto < actual.minuto - ventana:
            _, clave = activos.popleft()
            celdas[clave].popleft()
            if not celdas[clave]:
                del celdas[clave]

        x, y = floor(actual.x / radio), floor(actual.y / radio)
        for cx in range(x - 1, x + 2):
            for cy in range(y - 1, y + 2):
                for j in celdas.get((cx, cy), ()):
                    otro = focos[j]
                    dx, dy = actual.x - otro.x, actual.y - otro.y
                    d2 = dx * dx + dy * dy
                    if d2 <= radio2:
                        yield i, j, d2
        celdas[x, y].append(i)
        activos.append((i, (x, y)))


def agrupar(focos, config):
    """Entrada ordenada por fecha UTC. Un foco pertenece a un único grupo."""
    radio, ventana = config["radio_m"], config["ventana_h"] * 60
    grupos = Componentes(focos)
    snpp = [f.satelite == "S-NPP" for f in focos]
    cercanos = {}
    for i, j, d2 in vecinos(focos, range(len(focos)), radio, ventana):
        if snpp[i] and snpp[j]:
            grupos.unir(i, j)
        elif snpp[i] != snpp[j]:
            principal, apoyo = (i, j) if snpp[i] else (j, i)
            # Mismo peso para la distancia y el desfase relativos a sus umbrales.
            dt = focos[i].minuto - focos[j].minuto
            candidato = (d2 / radio**2 + (dt / ventana)**2, principal)
            if apoyo not in cercanos or candidato < cercanos[apoyo]:
                cercanos[apoyo] = candidato

    for apoyo, (_, principal) in cercanos.items():
        grupos.unir(apoyo, principal)

    # NOAA puede ampliar un grupo o cubrir un hueco. Nunca hace de puente
    # entre dos componentes distintos ya identificados por S-NPP.
    secundarios = (i for i in range(len(focos)) if not snpp[i])
    for i, j, _ in vecinos(focos, secundarios, radio, ventana):
        grupos.unir(i, j, proteger=True)

    miembros = defaultdict(list)
    for i in range(len(focos)):
        miembros[grupos.raiz(i)].append(i)
    return [g for g in miembros.values() if len(g) >= 2], set(cercanos)
