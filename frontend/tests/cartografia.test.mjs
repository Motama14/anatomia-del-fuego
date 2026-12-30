import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { validateStyleMin } from '@maplibre/maplibre-gl-style-spec';
import { crearAmbito } from '../src/app/historico/ambito.ts';
import { capasOSM, ELEVACIONES, FUENTE_OSM, sombreado, TIPOGRAFIA, vistaInicial } from '../src/app/historico/cartografia.ts';

const archivo = new URL('../src/assets/espana.geojson', import.meta.url);
const espana = crearAmbito(JSON.parse(readFileSync(archivo, 'utf8')));

test('el mapa conserva la Península española y las Baleares, incluidos enclaves', () => {
  for (const [longitud, latitud] of [[-3.7,40.42], [-8.72,42.23], [2.65,39.57], [4.26,39.89],
    [1.43,38.91], [1.43,38.7], [1.981,42.464]]) {
    assert.ok(espana.contiene({longitud, latitud}), String([longitud,latitud]));
  }
  for (const [longitud, latitud] of [[-9.14,38.72], [-8.61,41.15], [2.89,42.7], [1.52,42.51],
    [-5.35,35.89], [-2.94,35.29], [-15.43,28.12], [0,39]]) {
    assert.equal(espana.contiene({longitud, latitud}), false, String([longitud,latitud]));
  }
  assert.equal(espana.mascara.coordinates.length, JSON.parse(readFileSync(archivo,'utf8')).geometry.coordinates.length + 1);
});

test('al desplazar la cámara se mantiene territorio en pantalla', () => {
  assert.deepEqual(espana.centroProximo(2.65,39.57,.01), [2.65,39.57]);
  const [lon,lat] = espana.centroProximo(-8.61,41.15,.01);
  assert.ok(Math.hypot(lon+8.61,lat-41.15) > .5);
  assert.ok(espana.contiene({longitud:lon, latitud:lat+.03}) ||
            espana.contiene({longitud:lon+.03, latitud:lat}));
});

for (const claro of [false, true]) {
  for (const relieve of [false, true]) {
    const nombre = (claro ? 'claro' : 'oscuro') + (relieve ? ' con relieve' : ' sin relieve');
    test('MapLibre acepta el mapa ' + nombre, () => {
      const layers = capasOSM(claro, espana.rotulos);
      assert.ok(layers.filter(l => l['source-layer'] === 'place').every(l => l.filter[2][0] === 'within'));
      const sources = { osm: FUENTE_OSM };
      const agua = layers.findIndex(c => c.id === 'agua');
      assert.ok(agua > 0);
      if (relieve) {
        sources.alturas = ELEVACIONES;
        layers.splice(agua, 0, sombreado(claro));
      }
      assert.equal(layers.some(c => c.type === 'hillshade'), relieve);
      assert.equal(new Set(layers.map(c => c.id)).size, layers.length);
      const errores = validateStyleMin({version: 8, glyphs: TIPOGRAFIA, sources, layers});
      assert.deepEqual(errores.map(e => e.message), []);
    });
  }
}

test('la cuadrícula no necesita red ni almacenamiento y una preferencia dañada se ignora', () => {
  const claro = () => '{"base":"claro","relieve":true}';
  assert.deepEqual(vistaInicial(false, claro), {base:'cuadricula', relieve:false});
  assert.deepEqual(vistaInicial(true, claro), {base:'claro', relieve:true});
  assert.deepEqual(vistaInicial(true, () => '{"base":"cuadricula","relieve":true}'), {base:'cuadricula', relieve:false});
  assert.deepEqual(vistaInicial(true, () => '{'), {base:'oscuro', relieve:false});
  assert.deepEqual(vistaInicial(true, () => { throw Error('Bloqueado'); }), {base:'oscuro', relieve:false});
});
