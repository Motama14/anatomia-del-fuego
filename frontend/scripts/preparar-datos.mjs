import { copyFileSync, mkdirSync, existsSync, readFileSync, rmSync } from 'node:fs';
import { createHash } from 'node:crypto';

const salida = '../datos/salida/';
const validacion = salida + 'validacion/';
const datos = salida + 'incendios.json';
// En desarrollo Vite sirve public/. Al compilar escribimos directamente en dist/.
const destino = process.argv[2];
if (!['public', 'dist'].includes(destino)) throw new Error('Destino esperado: public o dist');
const historico = destino + '/historico/';
const original = historico + 'incendios.json';
const ajustado = historico + 'ajustado.json';
const ficheros = ['incendios.csv', 'focos.csv', 'resumen.json'];
function validado() {
  if (!['control.json', 'original_todos.json', 'ajustado_todos.json'].every(f => existsSync(validacion + f))
      || !ficheros.every(f => existsSync(salida + f))) return false;
  const hash = createHash('sha256');
  for (const f of ficheros) hash.update(readFileSync(salida + f));
  return hash.digest('hex') === JSON.parse(readFileSync(validacion + 'control.json', 'utf8')).huella;
}
if (existsSync(datos)) {
  mkdirSync(historico, {recursive:true});
  if (validado()) {
    copyFileSync(validacion + 'original_todos.json', original);
    copyFileSync(validacion + 'ajustado_todos.json', ajustado);
  } else {
    rmSync(ajustado, {force:true});
    copyFileSync(datos, original);
  }
} else {
  rmSync(ajustado, {force:true});
  rmSync(original, {force:true});
  console.warn('Sin datos locales. Ejecuta python -m datos.historico o usa la API con ?api.');
}
