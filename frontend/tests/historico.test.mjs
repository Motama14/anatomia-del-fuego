import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { cobertura, filtrar, leerHistorico, MODELO_INICIAL, porAnio, porEstado, preparar, provinciasDelLote } from '../src/app/historico/datos.ts';

const fichas = [
  { id: 'a', inicio: '2023-12-31T21:00:00Z', fin: '2023-12-31T23:15:00Z', snpp: 2, coincidencias: 0, numFocos: 2 },
  { id: 'b', inicio: '2024-01-01T10:00:00Z', fin: '2024-01-01T11:00:00Z', snpp: 1, coincidencias: 3, numFocos: 4 },
  { id: 'c', inicio: '2024-01-02T10:00:00Z', fin: '2024-01-02T12:00:00Z', snpp: 0, coincidencias: 0, numFocos: 3 },
].map(preparar);

test('descartados fuera del mapa y estado aplicado al histograma y a la lista', () => {
  const filas = fichas.map((f, i) => ({...f, estado: ['probable', 'confirmado', 'descartado'][i]}));
  assert.equal(porEstado(filas).length, 2);
  assert.deepEqual(porEstado(filas, 'descartado'), []);
  const confirmados = porEstado(filas, 'confirmado');
  assert.deepEqual(filtrar(confirmados, cobertura(filas), -1).visibles, [filas[1]]);
  assert.deepEqual(porAnio(confirmados, cobertura(filas), -1).map(a => a.total), [0, 1]);
});

test('el filtro incluye los grupos solapados en hora de Madrid y las barras cuentan inicios', () => {
  const periodo = { desde: '2024-01-01', hasta: '2024-01-01' };
  const resultado = filtrar(fichas, periodo, -1);
  assert.deepEqual(resultado.visibles.map(f => f.id), ['a', 'b']);
  assert.equal(resultado.anteriores, 1);
  assert.deepEqual(resultado.conteo, [1, 1, 0]);
  assert.deepEqual(porAnio(fichas, cobertura(fichas), -1).map(a => a.total), [1, 2]);
});

test('la selección por origen no modifica los totales del resto de fuentes', () => {
  const periodo = cobertura(fichas);
  for (const [indice, ficha] of fichas.entries()) {
    const resultado = filtrar(fichas, periodo, indice);
    assert.deepEqual(resultado.visibles, [ficha]);
    assert.deepEqual(resultado.conteo, [1, 1, 1]);
  }
  assert.deepEqual(filtrar(fichas, periodo, -1).destacados.map(f => f.id), ['b', 'c', 'a']);
});

test('provincia secundaria y uso del suelo se combinan con estado, fecha y origen', () => {
  const filas = fichas.map((f, i) => ({...f, estado: 'confirmado', codigoMunicipioPrincipal: '37001',
    provinciaPrincipal: 'Salamanca', provincias: i === 1 ? ['37'] : ['37', '49'], suelo: 'forestal'}));
  assert.deepEqual(provinciasDelLote(filas), [['49', '49'], ['37', 'Salamanca']]);
  const ambas = porEstado(filas, 'confirmado', '49', 'forestal');
  assert.deepEqual(ambas, [filas[0], filas[2]]);
  assert.deepEqual(filtrar(ambas, {desde: '2024-01-01', hasta: '2024-01-01'}, 0).visibles, [filas[0]]);
  assert.deepEqual(porEstado(filas, 'probable', '49', 'forestal'), []);
  assert.deepEqual(porEstado(filas, '', '49', 'agricola'), []);
});

test('un intervalo invertido no da resultados', () => {
  const periodo = { desde: '2024-01-01', hasta: '2023-12-31' };
  assert.equal(filtrar(fichas, periodo, -1).visibles.length, 0);
});

test('el visor abre el modelo original aunque el ajustado esté disponible', async t => {
  const previos = ['document', 'location', 'fetch'].map(n => [n, Object.getOwnPropertyDescriptor(globalThis, n)]);
  const definir = (n, value) => Object.defineProperty(globalThis, n, {value, configurable: true, writable: true});
  t.after(() => previos.forEach(([n, d]) => d ? Object.defineProperty(globalThis, n, d) : delete globalThis[n]));
  const bloques = {
    'datos-viirs': {textContent: JSON.stringify([fichas[0]])},
    'datos-ajustados': {textContent: JSON.stringify([fichas[1]])},
  };
  assert.equal(MODELO_INICIAL, 'original');
  definir('document', {getElementById: id => bloques[id]});
  assert.deepEqual((await leerHistorico()).map(f => f.id), ['a']);
  assert.deepEqual((await leerHistorico(undefined, 'ajustado')).map(f => f.id), ['b']);

  const rutas = [];
  definir('document', {getElementById: () => null});
  definir('fetch', async ruta => { rutas.push(ruta); return {ok: true, status: 200, json: async () => []}; });
  definir('location', {search: ''});
  await leerHistorico();
  definir('location', {search: '?api'});
  await leerHistorico();
  assert.deepEqual(rutas, ['historico/incendios.json', '/api/historico/validacion?modelo=original']);
});

const datos = new URL('../../datos/salida/incendios.json', import.meta.url);
const resumen = new URL('../../datos/salida/resumen.json', import.meta.url);

test('antes del recorte territorial los recuentos coinciden con el resumen de Python', {
  skip: !existsSync(datos) || !existsSync(resumen),
}, () => {
  const todos = JSON.parse(readFileSync(datos, 'utf8')).map(preparar);
  const control = JSON.parse(readFileSync(resumen, 'utf8'));
  const periodo = cobertura(todos);
  const resultado = filtrar(todos, periodo, -1);
  assert.equal(resultado.visibles.length, control.incendiosProbables);
  assert.deepEqual(resultado.conteo, [control.soloSnpp, control.snppConApoyo, control.soloNoaa]);
  const totales = porAnio(todos, periodo, -1);
  for (const { anio, total } of control.porAnio) {
    assert.equal(totales.find(a => a.anio === anio)?.total, total);
  }
});
