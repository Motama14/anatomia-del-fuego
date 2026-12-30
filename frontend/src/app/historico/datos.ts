export interface Incendio {
  id: string;
  inicio: string;
  fin: string;
  fuentePrincipal: string;
  longitud: number;
  latitud: number;
  numFocos: number;
  frpMaxMw: number;
  estado: string;
  fuentesConfirmacion?: string[];
  distanciaMinM?: number | null;
  superficies?: { fuente: string; referencia: string; ha: number }[];
  suelo?: string;
  municipioPrincipal?: string | null;
  codigoMunicipioPrincipal?: string | null;
  provinciaPrincipal?: string | null;
  provincias?: string[];
  focosPorProximidad?: number;
  snpp: number;
  noaa20: number;
  noaa21: number;
  coincidencias: number;
  nrt: number;
}

export const ORIGENES = [
  { nombre: 'Solo S-NPP', color: '#ff8054' },
  { nombre: 'S-NPP + NOAA', color: '#ffc16a' },
  { nombre: 'Solo NOAA', color: '#57cdc2' }
];

const formatoDia = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Madrid' });

export function preparar(e: Incendio) {
  return {
    ...e,
    desde: formatoDia.format(new Date(e.inicio)),
    hasta: formatoDia.format(new Date(e.fin)),
    origen: e.snpp ? (e.coincidencias ? 1 : 0) : 2
  };
}

export type Ficha = ReturnType<typeof preparar>;

export type Modelo = 'original' | 'ajustado';
export const MODELO_INICIAL: Modelo = 'original';

export function porEstado(fichas: Ficha[], estado = '', provincia = '', suelo = '') {
  return fichas.filter(f => f.estado !== 'descartado' && (!estado || f.estado === estado)
    && (!provincia || (provincia === 'sin' ? !f.provincias?.length : f.provincias?.includes(provincia)))
    && (!suelo || f.suelo === suelo));
}

export function provinciasDelLote(fichas: Ficha[]) {
  const provincias = new Map<string, string>();
  for (const f of fichas) {
    for (const codigo of f.provincias ?? []) {
      if (!provincias.has(codigo)) provincias.set(codigo, codigo);
    }
    if (f.codigoMunicipioPrincipal && f.provinciaPrincipal) {
      provincias.set(f.codigoMunicipioPrincipal.slice(0, 2), f.provinciaPrincipal);
    }
  }
  return [...provincias.entries()].sort((a, b) => a[1].localeCompare(b[1], 'es'));
}

export async function leerHistorico(signal?: AbortSignal, modelo: Modelo = MODELO_INICIAL): Promise<Ficha[]> {
  const original = modelo === 'original';
  const local = document.getElementById(original ? 'datos-viirs' : 'datos-ajustados');
  if (local?.textContent) return porEstado(JSON.parse(local.textContent).map(preparar));

  const enLinea = new URLSearchParams(location.search).has('api');
  const ruta = original ? 'historico/incendios.json' : 'historico/ajustado.json';
  let respuesta = await fetch(enLinea ? '/api/historico/validacion?modelo=' + modelo : ruta, { signal });
  if (enLinea && original && respuesta.status === 404) respuesta = await fetch('/api/historico', { signal });
  if (!respuesta.ok) throw new Error('Histórico no disponible');
  return porEstado((await respuesta.json()).map(preparar));
}

export interface Intervalo {
  desde: string;
  hasta: string;
}

export function cobertura(fichas: Ficha[]): Intervalo {
  let desde = fichas[0].desde;
  let hasta = fichas[0].hasta;
  for (const f of fichas) {
    if (f.desde < desde) desde = f.desde;
    if (f.hasta > hasta) hasta = f.hasta;
  }
  return { desde, hasta };
}

export function filtrar(fichas: Ficha[], { desde, hasta }: Intervalo, origen: number) {
  const conteo = ORIGENES.map(() => 0);
  let anteriores = 0;
  const visibles = fichas.filter(f => {
    if (desde > hasta || f.hasta < desde || f.desde > hasta) return false;
    conteo[f.origen]++;
    if (origen !== -1 && f.origen !== origen) return false;
    if (f.desde < desde) anteriores++;
    return true;
  });
  const destacados = [...visibles].sort((a, b) => b.numFocos - a.numFocos).slice(0, 20);
  return { visibles: visibles.length === fichas.length ? fichas : visibles, destacados, conteo, anteriores };
}

// Las barras cuentan inicios. Los filtros incluyen cualquier grupo activo durante el intervalo.
export function porAnio(fichas: Ficha[], limites: Intervalo, origen: number) {
  const primero = Number(limites.desde.slice(0, 4));
  const ultimo = Number(limites.hasta.slice(0, 4));
  const totales = Array<number>(ultimo - primero + 1).fill(0);
  for (const f of fichas) {
    if (origen === -1 || f.origen === origen) totales[Number(f.desde.slice(0, 4)) - primero]++;
  }
  const maximo = Math.max(1, ...totales);
  return totales.map((total, i) => ({ anio: primero + i, total, altura: total * 60 / maximo }));
}

function celda(valor: unknown): string {
  const texto = Array.isArray(valor)
    ? valor.map(v => typeof v === 'string' ? v : v.fuente + ' ' + v.referencia + ' (' + v.ha + ' ha)').join('|')
    : String(valor ?? '');
  return /[",\r\n]/.test(texto) ? '"' + texto.replaceAll('"', '""') + '"' : texto;
}

export function descargar(fichas: Ficha[]) {
  if (!fichas.length) return;
  const campos = Object.keys(fichas[0]).filter(c => !['desde', 'hasta', 'origen'].includes(c)) as (keyof Incendio)[];
  const filas = fichas.map(f => campos.map(c => celda(f[c])).join(','));
  const csv = new Blob([[campos.join(','), ...filas].join('\r\n')], {type: 'text/csv;charset=utf-8'});
  const enlace = document.createElement('a');
  enlace.href = URL.createObjectURL(csv);
  enlace.download = 'historico-viirs.csv';
  enlace.click();
  setTimeout(() => URL.revokeObjectURL(enlace.href), 5000);
}
