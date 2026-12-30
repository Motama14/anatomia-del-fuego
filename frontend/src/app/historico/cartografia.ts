import type { LayerSpecification, SourceSpecification } from 'maplibre-gl';
import type { MultiPolygon } from 'geojson';

export type Base = 'oscuro' | 'claro' | 'cuadricula';
export type Vista = { base: Base; relieve: boolean };
export const SIN_RED: Vista = { base: 'cuadricula', relieve: false };
export const PREFERENCIA = 'historico.vista';

export function vistaInicial(enLinea = navigator.onLine, leer = () => localStorage.getItem(PREFERENCIA)): Vista {
  if (!enLinea) return SIN_RED;
  try {
    const vista = JSON.parse(leer() ?? 'null');
    if (vista?.base === 'cuadricula') return SIN_RED;
    if (vista?.base === 'oscuro' || vista?.base === 'claro') {
      return { base: vista.base, relieve: vista.relieve === true };
    }
  } catch { /* Algunos navegadores restringen el almacenamiento en archivos locales. */ }
  return { base: 'oscuro', relieve: false };
}

// El TileJSON permite seguir las actualizaciones de OpenFreeMap sin fijar una fecha.
export const FUENTE_OSM: SourceSpecification = {
  type: 'vector', url: 'https://tiles.openfreemap.org/planet'
};
export const TIPOGRAFIA = 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf';
export const ELEVACIONES: SourceSpecification = {
  type: 'raster-dem', tileSize: 256, maxzoom: 14, encoding: 'terrarium',
  tiles: ['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png']
};

export function sombreado(claro: boolean): LayerSpecification {
  return {
    id: 'relieve', type: 'hillshade', source: 'alturas',
    paint: {
      'hillshade-exaggeration': ['interpolate', ['linear'], ['zoom'], 5, 1, 10, .72, 14, .45],
      'hillshade-shadow-color': claro ? '#233438' : '#030a10',
      'hillshade-highlight-color': claro ? '#fffdf1' : '#abc1bc',
      'hillshade-accent-color': claro ? '#566d63' : '#101820'
    }
  };
}

// Capas del esquema OpenMapTiles. El sombreado se inserta debajo del agua y de los rótulos.
export function capasOSM(claro: boolean, territorio: MultiPolygon): LayerSpecification[] {
  const texto = claro ? '#2a3943' : '#e1eaef';
  const halo = claro ? '#fffef7' : '#18242d';
  const agua = claro ? '#a4d3e6' : '#0e202e';
  const capas: LayerSpecification[] = [
    { id: 'tierra', type: 'background', paint: { 'background-color': claro ? '#efece3' : '#293843' } },
    { id: 'vegetacion', type: 'fill', source: 'osm', 'source-layer': 'landcover',
      filter: ['in', 'class', 'wood', 'grass', 'scrub'],
      paint: { 'fill-color': claro ? '#a1c99e' : '#285249', 'fill-opacity': .56 } },
    { id: 'urbano', type: 'fill', source: 'osm', 'source-layer': 'landuse', minzoom: 8,
      filter: ['in', 'class', 'residential', 'industrial', 'commercial'],
      paint: { 'fill-color': claro ? '#d9d4cd' : '#455362', 'fill-opacity': .6 } },
    { id: 'agua', type: 'fill', source: 'osm', 'source-layer': 'water', paint: { 'fill-color': agua } },
    { id: 'rios', type: 'line', source: 'osm', 'source-layer': 'waterway', minzoom: 7,
      paint: { 'line-color': agua, 'line-width': ['interpolate', ['linear'], ['zoom'], 7, .6, 14, 2.5] } },
    { id: 'edificios', type: 'fill', source: 'osm', 'source-layer': 'building', minzoom: 13,
      paint: { 'fill-color': claro ? '#c1bdb7' : '#53616c' } },
    { id: 'calles', type: 'line', source: 'osm', 'source-layer': 'transportation', minzoom: 9,
      filter: ['in', 'class', 'minor', 'tertiary', 'service', 'secondary', 'track'],
      paint: { 'line-color': claro ? '#ffffff' : '#637380', 'line-opacity': .7,
        'line-width': ['interpolate', ['linear'], ['zoom'], 9, .4, 14, 2.1] } },
    { id: 'carreteras', type: 'line', source: 'osm', 'source-layer': 'transportation', minzoom: 5,
      filter: ['in', 'class', 'motorway', 'trunk', 'primary'],
      paint: { 'line-color': claro ? '#c39a6f' : '#8d9ba4', 'line-opacity': .65,
        'line-width': ['interpolate', ['linear'], ['zoom'], 5, .45, 10, 1.6, 14, 4] } },
    { id: 'limites', type: 'line', source: 'osm', 'source-layer': 'boundary',
      filter: ['all', ['<=', 'admin_level', 6], ['!=', 'maritime', 1]],
      paint: { 'line-color': claro ? '#777889' : '#9aabb7', 'line-opacity': .75,
        'line-width': ['step', ['get', 'admin_level'], 1.5, 3, .9, 5, .5] } },
    { id: 'nombres-vias', type: 'symbol', source: 'osm', 'source-layer': 'transportation_name', minzoom: 12,
      layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'],
        'text-font': ['Noto Sans Regular'], 'text-size': 11 },
      paint: { 'text-color': texto, 'text-halo-color': halo, 'text-halo-width': 1.3 } }
  ];
  // Los núcleos mayores tienen prioridad de colocación sobre los pequeños.
  for (const [clase, zoom, tamano] of [['village', 10, 11], ['town', 7, 12], ['city', 4, 14]] as const) {
    capas.push({
      id: 'nombre-' + clase, type: 'symbol', source: 'osm', 'source-layer': 'place', minzoom: zoom,
      filter: ['all', ['==', ['get', 'class'], clase], ['within', territorio]],
      layout: {
        'text-field': ['coalesce', ['get', 'name:es'], ['get', 'name']],
        'text-font': [clase === 'city' ? 'Noto Sans Bold' : 'Noto Sans Regular'],
        'text-size': ['interpolate', ['linear'], ['zoom'], 5, tamano - 2, 10, tamano + 1],
        'text-padding': 6, 'symbol-sort-key': ['get', 'rank']
      },
      paint: { 'text-color': texto, 'text-halo-color': halo, 'text-halo-width': 1.6 }
    });
  }
  return capas;
}
