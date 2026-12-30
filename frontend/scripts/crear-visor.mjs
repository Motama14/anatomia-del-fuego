// Distribución para abrir con doble clic. Solo la cartografía en línea requiere red.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';

const base = 'dist/';
const leer = nombre => readFileSync(base + nombre, 'utf8');
if (existsSync(base + 'historico/incendios.json')) {
  const datos = leer('historico/incendios.json').replaceAll('<', '\\u003c');
  const ajustado = existsSync(base + 'historico/ajustado.json')
    ? '<script id="datos-ajustados" type="application/json">' + leer('historico/ajustado.json').replaceAll('<', '\\u003c') + '</script>'
    : '';
  const licencias = leer('.vite/license.md').replaceAll('</script', '<\\/script');
  const html = leer('index.html')
    .replace('</body>', () => '<script type="text/plain" id="licencias">' + licencias + '</script></body>')
    .replace(/<link[^>]*href="\.\/(assets\/[^"]+\.css)"[^>]*>/, (_, ruta) => '<style>' + leer(ruta) + '</style>')
    .replace('<body>', () => '<body><script id="datos-viirs" type="application/json">' + datos + '</script>' + ajustado)
    .replace(/<script[^>]*src="\.\/(assets\/[^"]+\.js)"[^>]*><\/script>/, (_, ruta) =>
      '<script type="module">' + leer(ruta).replaceAll('</script', '<\\/script') + '</script>');
  if (!html.includes('<script type="module">') || !html.includes('datos-viirs') || !html.includes('<style>')) {
    throw new Error('No se pudo empaquetar el visor autónomo');
  }
  writeFileSync('../datos/salida/visor.html', html);
}
