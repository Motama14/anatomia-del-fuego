import { useEffect, useMemo, useRef, useState } from 'react';
import { cobertura, descargar, filtrar, leerHistorico, ORIGENES, porAnio, porEstado, provinciasDelLote, type Ficha, type Intervalo, type Modelo } from './datos';
import { espana, Mapa } from './mapa';
import { PREFERENCIA, SIN_RED, vistaInicial, type Vista } from './cartografia';

const dia = new Intl.DateTimeFormat('es-ES', { timeZone: 'Europe/Madrid', day: 'numeric', month: 'short', year: 'numeric' });
const fecha = new Intl.DateTimeFormat('es-ES', { timeZone: 'Europe/Madrid', dateStyle: 'medium', timeStyle: 'short' });
const numero = new Intl.NumberFormat('es-ES', { useGrouping: 'always' }).format;
const estados: Record<string, string> = { confirmado: 'Confirmado', probable: 'Probable', posible_quema: 'Posible quema' };
const suelos: Record<string, string> = { forestal: 'Forestal', agricola: 'Agrícola', industrial: 'Industrial',
  urbano: 'Urbano', mixto: 'Mixto', otro: 'Otro', no_disponible: 'Sin datos' };
const nombreFuente = (s: string) => s === 'esfire30' ? 'ESFire30' : s.toUpperCase();

export function Historico() {
  const [modelo, setModelo] = useState<Modelo>(() =>
    document.getElementById('datos-viirs') && !document.getElementById('datos-ajustados') ? 'original' : 'ajustado');
  const [vista, setVista] = useState(vistaInicial);
  const [fichas, setFichas] = useState<Ficha[]>();
  const [error, setError] = useState(false);

  useEffect(() => {
    const solicitud = new AbortController();
    leerHistorico(solicitud.signal, modelo)
      .then(datos => { if (!solicitud.signal.aborted) setFichas(datos.filter(espana.contiene)); })
      .catch(() => { if (!solicitud.signal.aborted) setError(true); });
    return () => solicitud.abort();
  }, [modelo]);

  function cambiar(m: Modelo) {
    if (m === modelo) return;
    setFichas(undefined);
    setError(false);
    setModelo(m);
  }
  if (fichas?.length) return <Visor fichas={fichas} modelo={modelo} cambiar={cambiar} vista={vista} setVista={setVista} />;

  const usaApi = new URLSearchParams(location.search).has('api');
  const aviso = error
    ? usaApi ? 'No se pudo consultar la API del histórico.' : 'Histórico no disponible. Genera los archivos con python -m datos.historico.'
    : fichas ? 'El histórico no contiene observaciones.' : 'Procesando las observaciones…';
  return <><Cabecera visibles={[]} /><div className="aviso" role="status">{aviso}
    {modelo === 'ajustado' && (error || fichas) && <p><button className="texto" onClick={() => cambiar('original')}>Volver al original</button></p>}
  </div></>;
}

function Cabecera({ visibles }: { visibles: Ficha[] }) {
  return (
    <header>
      <div className="marca">
        <svg viewBox="0 0 32 40" width="31" height="38" aria-hidden="true">
          <path fill="#ff774c" d="M17 1C19 11 8 14 9 23c-3-2-4-5-4-7C-6 34 9 39 16 39S32 34 31 23c0-7-8-17-14-22Z"/>
          <path fill="#ffd189" d="M18 16c2 6-7 9-7 15a6 6 0 1 0 12 0c0-6-2-11-5-15Z"/>
        </svg>
        Anatomía del Fuego
      </div>
      <h1>Histórico de incendios</h1>
      <span className="fuente">FIRMS / VIIRS</span>
      <button className="descarga" onClick={() => descargar(visibles)} disabled={!visibles.length}>
        <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
          <path d="M10 1v12m-5-5 5 5 5-5M2 13v5h16v-5"/>
        </svg> Exportar CSV
      </button>
    </header>
  );
}

interface OpcionesVisor {
  fichas: Ficha[];
  modelo: Modelo;
  cambiar: (m: Modelo) => void;
  vista: Vista;
  setVista: React.Dispatch<React.SetStateAction<Vista>>;
}

function Visor({ fichas, modelo, cambiar, vista, setVista }: OpcionesVisor) {
  const validado = fichas[0].fuentesConfirmacion !== undefined;
  const [estado, setEstado] = useState('');
  const [provincia, setProvincia] = useState('');
  const [suelo, setSuelo] = useState('');
  const provincias = useMemo(() => provinciasDelLote(fichas), [fichas]);
  const clases = useMemo(() => new Set(fichas.map(f => f.suelo)), [fichas]);
  const conSuelo = [...clases].some(c => c && c !== 'no_disponible');
  const candidatas = useMemo(() => porEstado(fichas, estado, provincia, suelo), [fichas, estado, provincia, suelo]);
  const limites = useMemo(() => cobertura(fichas), [fichas]);
  const [intervalo, setIntervalo] = useState(limites);
  const [origen, setOrigen] = useState(-1);
  const [id, seleccionar] = useState<string>();
  const [sinMapa, setSinMapa] = useState(false);
  const [avisoMapa, setAvisoMapa] = useState('');
  const lienzo = useRef<HTMLDivElement>(null);
  const mapa = useRef<Mapa | null>(null);

  const { visibles, destacados, conteo, anteriores } = useMemo(
    () => filtrar(candidatas, intervalo, origen), [candidatas, intervalo, origen]
  );
  const anios = useMemo(() => porAnio(candidatas, limites, origen), [candidatas, limites, origen]);
  const seleccion = id ? visibles.find(f => f.id === id) : undefined;

  useEffect(() => {
    if (!lienzo.current) return;
    function sinConexion() {
      setVista(SIN_RED);
      setAvisoMapa('Mapa en línea no disponible. Puedes seguir usando la cuadrícula.');
    }
    try {
      mapa.current = new Mapa(lienzo.current, fichas, seleccionar, fuente => {
        if (fuente === 'osm') return sinConexion();
        setVista(v => ({ ...v, relieve: false }));
        setAvisoMapa('No se pudo cargar el relieve. El mapa sigue disponible.');
      });
      window.addEventListener('offline', sinConexion);
    } catch {
      setSinMapa(true);
    }
    return () => {
      window.removeEventListener('offline', sinConexion);
      mapa.current?.destruir();
      mapa.current = null;
    };
  }, [fichas, setVista]);

  useEffect(() => { mapa.current?.cambiarVista(vista); }, [vista]);
  useEffect(() => { mapa.current?.actualizar(visibles); }, [visibles]);
  useEffect(() => { mapa.current?.destacar(seleccion); }, [seleccion]);

  function aplicar(fechas: Intervalo, fuente = origen) {
    seleccionar(undefined);
    setIntervalo(fechas);
    setOrigen(fuente);
  }

  function elegirVista(nueva: Vista) {
    setAvisoMapa('');
    setVista(nueva);
    try { localStorage.setItem(PREFERENCIA, JSON.stringify(nueva)); } catch { /* Preferencia solo en memoria. */ }
  }

  return (
    <>
      <Cabecera visibles={visibles} />
      <main>
        <section className="atlas" aria-label="Distribución de los grupos de focos">
          <div className="mapa">
            <div ref={lienzo} className="lienzo" />
            {sinMapa ? <p className="aviso" role="status">Mapa no disponible. Comprueba que WebGL está activado.</p> : (
              <>
                <button className="encuadrar" onClick={() => mapa.current?.centrar()}
                        title="Encuadrar España peninsular y Baleares" aria-label="Encuadrar España peninsular y Baleares">
                  <svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                    <path d="M2 7V2h5m6 0h5v5m0 6v5h-5m-6 0H2v-5"/><circle cx="10" cy="10" r="2"/>
                  </svg>
                </button>
                <ControlesMapa vista={vista} elegir={elegirVista} aviso={avisoMapa} />
                <Creditos vista={vista} validado={validado} conSuelo={conSuelo} />
              </>
            )}
          </div>
          <div className="tiempo">
            <div className="fila">
              <h2>Grupos por año de inicio · 2026 provisional</h2>
              <button className="texto" onClick={() => aplicar(limites)}>Todos los años</button>
            </div>
            <div className="barras">
              {anios.map(({ anio, total, altura }) => {
                const inicio = anio + '-01-01';
                const fin = anio + '-12-31';
                return (
                  <button key={anio} title={anio + ' · ' + numero(total) + ' grupos'}
                          className={intervalo.desde <= fin && intervalo.hasta >= inicio ? 'activo' : ''}
                          onClick={() => aplicar({
                            desde: inicio < limites.desde ? limites.desde : inicio,
                            hasta: fin > limites.hasta ? limites.hasta : fin,
                          })}>
                    <small>{numero(total)}</small><i style={{ height: altura + '%' }}/><span>{anio}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </section>
        <aside>
          <section className="filtros">
            <div className="fila">
              <h2>Grupos de focos</h2>
              <button className="texto" onClick={() => { setEstado(''); setProvincia(''); setSuelo(''); aplicar(limites, -1); mapa.current?.centrar(); }}>
                Restablecer
              </button>
            </div>
            <div className="recuento">
              <strong className="total" aria-live="polite">{numero(visibles.length)}</strong>
              <span>España peninsular<br/>y Baleares</span>
            </div>
            {anteriores > 0 && (
              <p className="solapados">Incluye {anteriores} {anteriores === 1 ? 'grupo iniciado' : 'grupos iniciados'} antes del intervalo.</p>
            )}
            {validado && <div className="fechas validacion">
              <label>Modelo<select value={modelo} onChange={e => cambiar(e.target.value as Modelo)}>
                <option value="original">Original · ≥2 focos</option>
                <option value="ajustado">Ajustado · ≥1 foco</option>
              </select></label>
              <label>Estado<select value={estado} onChange={e => { seleccionar(undefined); setEstado(e.target.value); }}>
                <option value="">Todos</option>
                {Object.entries(estados).filter(([k]) => fichas.some(f => f.estado === k))
                  .map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select></label>
            </div>}
            {validado && <p className="cobertura">
              <b>{modelo === 'ajustado' ? '83,2' : '79,2'} %</b> de cobertura en EFFIS · &gt;30 ha · 2016–2025
            </p>}
            {(provincias.length > 0 || conSuelo) && <div className="fechas validacion">
              {provincias.length > 0 && <label>Provincia<select value={provincia} onChange={e => { seleccionar(undefined); setProvincia(e.target.value); }}>
                <option value="">Todas</option>
                {provincias.map(([cod, nombre]) => <option key={cod} value={cod}>{nombre}</option>)}
                <option value="sin">Sin asignar</option>
              </select></label>}
              {conSuelo && <label>Uso del suelo<select value={suelo} onChange={e => { seleccionar(undefined); setSuelo(e.target.value); }}>
                <option value="">Todos</option>
                {Object.entries(suelos).filter(([k]) => clases.has(k)).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select></label>}
            </div>}
            <div className="fechas">
              <label>Desde <input type="date" min={limites.desde} max={limites.hasta} value={intervalo.desde}
                onChange={e => aplicar({ ...intervalo, desde: e.target.value || limites.desde })} /></label>
              <label>Hasta <input type="date" min={limites.desde} max={limites.hasta} value={intervalo.hasta}
                onChange={e => aplicar({ ...intervalo, hasta: e.target.value || limites.hasta })} /></label>
            </div>
            {intervalo.desde > intervalo.hasta && <p role="alert">La fecha inicial debe ser anterior o igual a la final.</p>}
            <div className="origenes" role="group" aria-label="Filtrar por origen de los datos">
              {ORIGENES.map((o, i) => (
                <button className="origen" key={o.nombre} aria-pressed={origen === i}
                        onClick={() => aplicar(intervalo, origen === i ? -1 : i)}>
                  <i style={{ background: o.color }}/>{o.nombre}<b>{numero(conteo[i])}</b>
                </button>
              ))}
            </div>
          </section>
          {seleccion
            ? <Detalle key={seleccion.id} ficha={seleccion} cerrar={() => seleccionar(undefined)} />
            : <Destacados fichas={destacados} elegir={seleccionar} />}
          <footer>{validado ? 'Confirmado indica coincidencia con una referencia. Una detección sin coincidencias puede ser un incendio real.' : 'Grupos probables de VIIRS pendientes de validación externa.'}</footer>
        </aside>
      </main>
    </>
  );
}

function ControlesMapa({ vista, elegir, aviso }: { vista: Vista; elegir: (v: Vista) => void; aviso: string }) {
  const local = vista.base === 'cuadricula';
  return (
    <div className="controles-mapa">
      <div className="opciones-mapa">
        <div className="bases" role="group" aria-label="Mapa base">
          <button aria-pressed={vista.base === 'oscuro'} title="OpenStreetMap oscuro"
                  onClick={() => elegir({ ...vista, base: 'oscuro' })}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z"/></svg>Oscuro
          </button>
          <button aria-pressed={vista.base === 'claro'} title="OpenStreetMap claro"
                  onClick={() => elegir({ ...vista, base: 'claro' })}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg>Claro
          </button>
          <button aria-pressed={local} title="Cuadrícula sin conexión" onClick={() => elegir(SIN_RED)}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18m6-18v18M3 9h18M3 15h18"/></svg>Cuadrícula
          </button>
        </div>
        <button className="relieve" disabled={local} aria-pressed={vista.relieve}
                title={local ? 'Elige un mapa en línea para ver el relieve' : 'Mostrar u ocultar el relieve sombreado'}
                onClick={() => elegir({ ...vista, relieve: !vista.relieve })}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 19 9 5l4.5 9 3.5-6 5 11ZM6.5 10 9 12l2.5-2"/></svg>Relieve
        </button>
      </div>
      {aviso && <p role="status">{aviso}</p>}
    </div>
  );
}

function Creditos({ vista, validado, conSuelo }: { vista: Vista; validado: boolean; conSuelo: boolean }) {
  return (
    <div className="creditos">
      <span>NASA FIRMS · VIIRS{validado && ' · EFFIS · ESFire30 · EGIF'} · <a
        href="https://api-features.ign.es/collections/administrativeunit" target="_blank" rel="noopener noreferrer"
        title="Obra derivada de Unidades Administrativas 2026 CC BY 4.0 ign.es">© IGN 2026</a>
        {conSuelo && <> · <a href="https://centrodedescargas.cnig.es/CentroDescargas/corine-land-cover"
          target="_blank" rel="noopener noreferrer">Copernicus CORINE 2012/2018</a></>}</span>
      {vista.base !== 'cuadricula' && <span>
        <a href="https://openfreemap.org/" target="_blank" rel="noopener noreferrer">OpenFreeMap</a>
        {' · '}<a href="https://openmaptiles.org/" target="_blank" rel="noopener noreferrer">© OpenMapTiles</a>
        {' · '}<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap</a>
        {vista.relieve && <> · <a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md"
            target="_blank" rel="noopener noreferrer">Mapzen · Copernicus EU-DEM · USGS · NOAA</a></>}
      </span>}
    </div>
  );
}

function Destacados({ fichas, elegir }: { fichas: Ficha[]; elegir: (id: string) => void }) {
  return (
    <section className="lista">
      <h2>Grupos con más focos</h2>
      {fichas.map(f => (
        <button className="evento" key={f.id} onClick={() => elegir(f.id)}>
          <i style={{ background: ORIGENES[f.origen].color }}/>
          <span>{dia.format(new Date(f.inicio))}<small>{f.municipioPrincipal ?? (f.latitud + '°, ' + f.longitud + '°')}</small></span>
          <b>{numero(f.numFocos)} {f.numFocos === 1 ? 'foco' : 'focos'}</b><span aria-hidden="true">›</span>
        </button>
      ))}
      {!fichas.length && <p>Sin resultados para estos filtros.</p>}
    </section>
  );
}

function Detalle({ ficha: f, cerrar }: { ficha: Ficha; cerrar: () => void }) {
  return (
    <section className="detalle">
      <div className="fila">
        <h2>Ficha del incendio</h2>
        <button className="texto" onClick={cerrar}>Cerrar ×</button>
      </div>
      <h3>{f.municipioPrincipal ? f.municipioPrincipal + ' · ' + f.provinciaPrincipal : 'Sin municipio asignado'}</h3>
      <dl>
        <dt>Coordenadas</dt><dd>{f.latitud}°, {f.longitud}°</dd>
        {f.suelo && <><dt>Uso del suelo</dt><dd>{suelos[f.suelo]}</dd></>}
        {!!f.focosPorProximidad && <><dt>Por proximidad</dt><dd>{f.focosPorProximidad} a menos de 1 km</dd></>}
        <dt>Estado</dt><dd>{estados[f.estado] ?? f.estado}</dd>
        {!!f.fuentesConfirmacion?.length && <>
          <dt>Referencias</dt><dd>{f.fuentesConfirmacion.map(nombreFuente).join(' · ')}</dd>
          {!!f.superficies?.length && <><dt>Superficie declarada</dt><dd>{f.superficies.map(s =>
            <div key={s.fuente + ':' + s.referencia} title={s.referencia}>{numero(s.ha)} ha según {nombreFuente(s.fuente)}</div>)}</dd></>}
          {f.distanciaMinM != null && <><dt>Distancia mínima</dt><dd>{numero(f.distanciaMinM)} m</dd></>}
        </>}
        <dt>Primera detección</dt><dd>{fecha.format(new Date(f.inicio))}</dd>
        <dt>Última detección</dt><dd>{fecha.format(new Date(f.fin))}</dd>
        <dt>Fuente principal</dt><dd>{f.fuentePrincipal}</dd>
        <dt>FRP máxima</dt><dd>{numero(f.frpMaxMw)} MW</dd>
        <dt>Focos agrupados</dt><dd>{numero(f.numFocos)}</dd>
        <dt>S-NPP</dt><dd>{numero(f.snpp)}</dd>
        <dt>NOAA-20</dt><dd>{numero(f.noaa20)}</dd>
        <dt>NOAA-21</dt><dd>{numero(f.noaa21)}</dd>
        <dt>Coincidencias con S-NPP</dt><dd>{numero(f.coincidencias)}</dd>
        {f.nrt > 0 && <><dt>Provisionales (NRT)</dt><dd>{numero(f.nrt)}</dd></>}
      </dl>
      <p>Horas de Madrid. La posición corresponde al foco de mayor potencia de S-NPP o, si falta, de NOAA.</p>
    </section>
  );
}
