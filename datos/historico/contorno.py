"""Prepara la silueta del visor a partir de las unidades administrativas del IGN."""
import json
from pathlib import Path

import shapely as geo
from shapely.geometry import shape
from shapely.geometry.polygon import orient

RAIZ = Path(__file__).resolve().parents[2]
ORIGEN = RAIZ / "datos/descargas/ign-autonomias.geojson"
DESTINO = RAIZ / "frontend/src/assets/espana.geojson"
URL = "https://api-features.ign.es/collections/administrativeunit/items?nationallevel=https%3A%2F%2Finspire.ec.europa.eu%2Fcodelist%2FAdministrativeHierarchyLevel%2F2ndOrder&limit=25&f=json"


def generar():
    datos = json.loads(ORIGEN.read_bytes())
    unidades = datos["features"]
    if len(unidades) != datos["numberMatched"] or len(unidades) != 20:
        raise ValueError("Comprueba que se han descargado todas las unidades del IGN")
    # Se aplica el mismo límite sur que en la validación del histórico de VIIRS.
    partes = [p for u in unidades for p in geo.get_parts(shape(u["geometry"])) if p.bounds[1] >= 35.95]
    unidas = geo.union_all(partes)
    # Omitimos islotes y huecos menores de unos 5.000 m² a esta escala.
    minimo = 0.0000005
    poligonos = [geo.Polygon(p.exterior) for p in unidas.geoms if p.area >= minimo]
    if any(geo.Polygon(i).area >= minimo for p in unidas.geoms for i in p.interiors):
        raise ValueError("El contorno contiene huecos que deben conservarse")
    simplificado = geo.set_precision(geo.simplify(geo.MultiPolygon(poligonos), 0.00007), 0.00001)
    if not simplificado.is_valid or len(simplificado.geoms) >= 500:
        raise ValueError("Comprueba la geometría y el número de anillos para el recorte de MapLibre")
    contorno = geo.MultiPolygon([orient(p) for p in sorted(simplificado.geoms, key=lambda p: -p.area)])
    if any(geo.Polygon(i).area >= minimo for p in contorno.geoms for i in p.interiors):
        raise ValueError("La simplificación ha creado un hueco significativo")
    coordenadas = [[[(round(x, 5), round(y, 5)) for x, y in p.exterior.coords]] for p in contorno.geoms]
    # MapLibre evalúa «within» por cada topónimo. Evitamos reproyectar el contorno
    # de alta resolución completo para cada localidad.
    rotulos = geo.MultiPolygon([p for p in contorno.geoms if p.area > 0.00001]).simplify(0.002)
    salida = dict(type="Feature", bbox=[round(v, 5) for v in contorno.bounds],
                  geometry=dict(type="MultiPolygon", coordinates=coordenadas),
                  properties=dict(origen="Obra derivada de Unidades Administrativas CC-BY 4.0 ign.es",
                                  fecha=datos["timeStamp"][:10], url=URL,
                                  rotulos=json.loads(geo.to_geojson(rotulos))))
    if not shape(salida["geometry"]).is_valid:
        raise ValueError("El redondeo ha generado un contorno inválido")
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps(salida, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(contorno.geoms)} polígonos en {DESTINO}")


if __name__ == "__main__":
    generar()
