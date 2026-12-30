import type * as GeoJSON from 'geojson';
import { type GeoJSONSource, LngLat, Map, Marker, NavigationControl, ScaleControl } from 'maplibre-gl';
import { type Ficha, ORIGENES } from './datos';
import { capasOSM, ELEVACIONES, FUENTE_OSM, sombreado, TIPOGRAFIA, type Base, type Vista } from './cartografia';
import { crearAmbito } from './ambito';
import contorno from '../../assets/espana.geojson?raw';

const MARGEN = { top: 74, right: 45, bottom: 40, left: 45 };
export const espana = crearAmbito(JSON.parse(contorno));

function puntos(datos: Ficha[]): GeoJSON.FeatureCollection<GeoJSON.Point> {
  return {
    type: 'FeatureCollection',
    features: datos.map(f => ({
      type: 'Feature', properties: { id: f.id, origen: f.origen, focos: f.numFocos },
      geometry: { type: 'Point', coordinates: [f.longitud, f.latitud] }
    }))
  };
}

function cuadricula(): GeoJSON.FeatureCollection<GeoJSON.LineString> {
  const lineas: GeoJSON.Feature<GeoJSON.LineString>[] = [];
  function linea(coordinates: number[][]) {
    lineas.push({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates } });
  }
  for (let x = -26; x <= 20; x++) linea([[x, 20], [x, 60]]);
  for (let y = 20; y <= 60; y++) linea([[-26, y], [20, y]]);
  return { type: 'FeatureCollection', features: lineas };
}

export class Mapa {
  private mapa: Map;
  private marcador?: Marker;
  private datos: Ficha[] = [];
  private observador: ResizeObserver;
  private listo = false;
  private vista?: Vista;
  private base?: Base;
  private capas: string[] = [];
  private fallos = { osm: 0, alturas: 0 };

  constructor(elemento: HTMLElement, todos: Ficha[], seleccionar: (id: string) => void,
              fallo: (fuente: 'osm' | 'alturas') => void) {
    this.datos = todos;
    const mapa = this.mapa = new Map({
      container: elemento, bounds: espana.limites, fitBoundsOptions: { padding: MARGEN },
      maxZoom: 14, minZoom: 3, renderWorldCopies: false, attributionControl: false,
      locale: { 'NavigationControl.ZoomIn': 'Acercar', 'NavigationControl.ZoomOut': 'Alejar', 'Map.Title': 'Mapa de incendios' },
      dragRotate: false, pitchWithRotate: false,
      style: {
        version: 8, glyphs: TIPOGRAFIA,
        sources: {
          reticula: { type: 'geojson', data: cuadricula() },
          recorte: { type: 'geojson', data: espana.mascara, maxzoom: 14, tolerance: .25 },
          incendios: { type: 'geojson', data: puntos(todos), maxzoom: 11 }
        },
        layers: [
          { id: 'fondo', type: 'background', paint: { 'background-color': '#101b23' } },
          { id: 'lineas', source: 'reticula', type: 'line',
            paint: { 'line-color': '#24313a', 'line-width': 1 } },
          { id: 'marcas', source: 'incendios', type: 'circle',
            paint: {
              'circle-radius': ['interpolate', ['linear'], ['zoom'],
                4, ['step', ['get', 'focos'], 1.15, 20, 1.9, 100, 2.7],
                8, ['step', ['get', 'focos'], 3, 20, 4.5, 100, 6],
                12, 8],
              'circle-color': ['match', ['get', 'origen'],
                0, ORIGENES[0].color, 1, ORIGENES[1].color, ORIGENES[2].color],
              'circle-opacity': ['interpolate', ['linear'], ['zoom'], 4, .68, 8, .95],
              'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 6, 0, 10, 1],
              'circle-stroke-color': '#14202a'
            }
          },
          { id: 'exterior', source: 'recorte', type: 'fill',
            paint: { 'fill-color': '#0e202e', 'fill-antialias': false } },
          { id: 'contorno', source: 'recorte', type: 'line',
            paint: { 'line-color': '#859eaa', 'line-width': 1.15 } }
        ]
      }
    });
    mapa.touchZoomRotate.disableRotation();
    mapa.addControl(new NavigationControl({ showCompass: false }), 'top-right');
    mapa.addControl(new ScaleControl({ maxWidth: 100, unit: 'metric' }), 'bottom-left');
    mapa.once('style.load', () => {
      this.listo = true;
      if (this.datos !== todos) mapa.getSource<GeoJSONSource>('incendios')?.setData(puntos(this.datos));
      if (this.vista) this.aplicarVista(this.vista);
    });
    mapa.on('sourcedata', e => {
      if (e.tile?.state === 'loaded' && (e.sourceId === 'osm' || e.sourceId === 'alturas')) this.fallos[e.sourceId] = 0;
    });
    mapa.on('error', e => {
      const { sourceId, tile } = e as typeof e & { sourceId?: string; tile?: unknown };
      if (sourceId !== 'osm' && sourceId !== 'alturas') {
        console.error(e.error);
        return;
      }
      // Una tesela aislada puede fallar sin afectar al resto del mapa.
      if (!tile || ++this.fallos[sourceId] === 3) fallo(sourceId);
    });
    mapa.on('click', e => {
      const {x, y} = e.point;
      const candidatos = mapa.queryRenderedFeatures([[x-6, y-6], [x+6, y+6]], {layers: ['marcas']});
      const distancia = (f: typeof candidatos[number]) => {
        const [lon,lat] = (f.geometry as GeoJSON.Point).coordinates;
        return mapa.project([lon,lat]).dist(e.point);
      };
      candidatos.sort((a,b) => distancia(a) - distancia(b));
      if (candidatos.length) seleccionar(candidatos[0].properties['id']);
    });
    mapa.on('mouseenter', 'marcas', () => mapa.getCanvas().style.cursor = 'pointer');
    mapa.on('mouseleave', 'marcas', () => mapa.getCanvas().style.cursor = '');
    this.observador = new ResizeObserver(() => {
      const general = mapa.getZoom() <= mapa.getMinZoom() + .001;
      mapa.resize();
      this.limitarCamara(general);
    });
    this.observador.observe(elemento);
    this.limitarCamara(true);
  }

  private limitarCamara(general: boolean) {
    const mapa = this.mapa;
    const encuadre = mapa.cameraForBounds(espana.limites, { padding: MARGEN });
    if (!encuadre?.center || encuadre.zoom == null) return;
    const minimo = encuadre.zoom;
    const [oeste, sur, este, norte] = espana.limites;
    const origen = LngLat.convert(encuadre.center);
    const lienzo = mapa.getContainer();
    const lado = Math.min(lienzo.clientWidth, lienzo.clientHeight);
    // maxBounds por sí solo recortaría el país en pantallas alargadas.
    // Al alejar volvemos progresivamente al encuadre de la Península y Baleares.
    mapa.setMinZoom(minimo);
    mapa.setTransformConstrain((centro, zoom) => {
      const margen = Math.max(0, Math.min(1, zoom - minimo));
      const limitar = (valor: number, eje: number, min: number, max: number) =>
        Math.max(eje + (min - eje) * margen, Math.min(eje + (max - eje) * margen, valor));
      const lon = limitar(centro.lng, origen.lng, oeste, este);
      const lat = limitar(centro.lat, origen.lat, sur, norte);
      const radio = lado * .2 * 360 / (512 * 2 ** zoom);
      return { center: new LngLat(...espana.centroProximo(lon, lat, radio)), zoom };
    });
    if (general) mapa.jumpTo(encuadre);
  }

  cambiarVista(vista: Vista) {
    this.vista = vista;
    if (this.listo) this.aplicarVista(vista);
  }

  private aplicarVista({ base, relieve }: Vista) {
    const mapa = this.mapa;
    const mostrarRelieve = relieve && base !== 'cuadricula';
    if (mapa.getLayer('relieve')) mapa.removeLayer('relieve');
    if (!mostrarRelieve && mapa.getSource('alturas')) mapa.removeSource('alturas');
    if (this.base !== base) {
      this.cambiarBase(base);
      this.base = base;
    }
    if (mostrarRelieve) {
      if (!mapa.getSource('alturas')) {
        this.fallos.alturas = 0;
        mapa.addSource('alturas', ELEVACIONES);
      }
      mapa.addLayer(sombreado(base === 'claro'), 'agua');
    }
  }

  private cambiarBase(base: Base) {
    // Se mantienen la cámara, la capa de incendios, sus filtros y el marcador.
    const mapa = this.mapa;
    const local = base === 'cuadricula';
    const claro = base === 'claro';
    for (const id of this.capas) mapa.removeLayer(id);
    this.capas = [];
    mapa.setPaintProperty('exterior', 'fill-color', claro ? '#b9dbe9' : local ? '#091219' : '#0e202e');
    mapa.setPaintProperty('contorno', 'line-color', claro ? '#567d91' : '#859eaa');
    mapa.setLayoutProperty('lineas', 'visibility', local ? 'visible' : 'none');
    mapa.setPaintProperty('marcas', 'circle-stroke-width',
      ['interpolate', ['linear'], ['zoom'], 6, claro ? .65 : 0, 10, 1]);
    mapa.setPaintProperty('marcas', 'circle-opacity',
      ['interpolate', ['linear'], ['zoom'], 4, claro ? .94 : .68, 8, .95]);
    if (local) {
      if (mapa.getSource('osm')) mapa.removeSource('osm');
      return;
    }
    if (!mapa.getSource('osm')) {
      this.fallos.osm = 0;
      mapa.addSource('osm', FUENTE_OSM);
    }
    for (const capa of capasOSM(claro, espana.rotulos)) {
      // Los nombres ya filtrados se dibujan completos, también junto a la costa.
      mapa.addLayer(capa, capa.type === 'symbol' && capa['source-layer'] === 'place' ? undefined : 'marcas');
      this.capas.push(capa.id);
    }
  }

  actualizar(datos: Ficha[]) {
    if (datos === this.datos) return;
    this.datos = datos;
    if (this.listo) this.mapa.getSource<GeoJSONSource>('incendios')?.setData(puntos(datos));
  }

  destacar(f?: Ficha) {
    this.marcador?.remove();
    if (!f) return;
    const anillo = document.createElement('div');
    anillo.className = 'anillo';
    const punto: [number, number] = [f.longitud, f.latitud];
    this.marcador = new Marker({element: anillo}).setLngLat(punto).addTo(this.mapa);
    this.mapa.easeTo({ center: punto, zoom: Math.max(this.mapa.getZoom(), 7.5), duration: 500 });
  }

  centrar() {
    this.mapa.fitBounds(espana.limites, { padding: MARGEN, duration: 500 });
  }

  destruir() {
    this.observador.disconnect();
    this.mapa.remove();
  }
}
