import type { Feature, MultiPolygon, Polygon, Position } from 'geojson';

type Limites = [number, number, number, number];
type Segmento = [Position, Position];

export function crearAmbito(contorno: Feature<MultiPolygon, { rotulos: MultiPolygon }>) {
  const limites = contorno.bbox as Limites;
  const { rotulos } = contorno.properties;
  const [oeste, sur, este, norte] = limites;
  // El generador del IGN deja un anillo exterior por isla o parte de la Península.
  const anillos = contorno.geometry.coordinates.map(poligono => poligono[0]);
  const mascara: Polygon = {
    type: 'Polygon',
    coordinates: [
      [[-179, -85], [179, -85], [179, 85], [-179, 85], [-179, -85]],
      ...anillos.map(anillo => anillo.slice().reverse())
    ]
  };

  // Acotamos el cruce del rayo horizontal a los bordes de la misma franja de latitud.
  const franjas = new Map<number, Segmento[]>();
  const franja = (lat: number) => Math.floor(lat * 100);
  for (const anillo of anillos) {
    for (let i = 1; i < anillo.length; i++) {
      const a = anillo[i - 1], b = anillo[i];
      const inicio = franja(Math.min(a[1], b[1]));
      const fin = franja(Math.max(a[1], b[1]));
      for (let j = inicio; j <= fin; j++) {
        if (!franjas.has(j)) franjas.set(j, []);
        franjas.get(j)!.push([a, b]);
      }
    }
  }

  function contiene({ longitud: x, latitud: y }: { longitud: number; latitud: number }) {
    if (x < oeste || x > este || y < sur || y > norte) return false;
    let dentro = false;
    for (const [a, b] of franjas.get(franja(y)) ?? []) {
      if ((a[1] > y) === (b[1] > y)) continue;
      const cruce = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]);
      if (x < cruce) dentro = !dentro;
    }
    return dentro;
  }
  // Al arrastrar cerca de una frontera se puede ver el exterior, pero siempre
  // dejamos parte del territorio en pantalla, incluso en los extremos del mapa.
  function centroProximo(x: number, y: number, radio: number): [number, number] {
    if (contiene({ longitud: x, latitud: y })) return [x, y];
    let distancia2 = Infinity, px = x, py = y;
    for (const [anillo] of rotulos.coordinates) {
      for (let i = 1; i < anillo.length; i++) {
        const [ax, ay] = anillo[i - 1], [bx, by] = anillo[i];
        const dx = bx - ax, dy = by - ay;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)));
        const sx = ax + t * dx, sy = ay + t * dy;
        const d2 = (x - sx) ** 2 + (y - sy) ** 2;
        if (d2 <= radio ** 2) return [x, y];
        if (d2 < distancia2) {
          distancia2 = d2;
          px = sx;
          py = sy;
        }
      }
    }
    const proporcion = radio / Math.sqrt(distancia2);
    return [px + (x - px) * proporcion, py + (y - py) * proporcion];
  }
  return { limites, mascara, contiene, rotulos, centroProximo };
}
