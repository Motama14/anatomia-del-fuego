CREATE EXTENSION IF NOT EXISTS postgis;

-- Cada lote es una instantánea completa. La publicación se hace en una sola transacción.
CREATE TABLE lote_historico (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    huella text UNIQUE NOT NULL,
    resumen jsonb NOT NULL,
    activo boolean NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX lote_historico_activo ON lote_historico (activo) WHERE activo;

CREATE TABLE incendio_historico (
    lote_id bigint NOT NULL REFERENCES lote_historico,
    id uuid NOT NULL,
    inicio timestamptz NOT NULL,
    fin timestamptz NOT NULL CHECK (fin >= inicio),
    geometria geometry(Point,4326) NOT NULL,
    fuente_principal text NOT NULL,
    num_focos integer NOT NULL CHECK (num_focos >= 2),
    snpp integer NOT NULL,
    noaa20 integer NOT NULL,
    noaa21 integer NOT NULL,
    coincidencias integer NOT NULL,
    nrt integer NOT NULL,
    frp_max_mw double precision NOT NULL,
    estado text NOT NULL CHECK (estado IN ('probable','confirmado')),
    PRIMARY KEY (lote_id, id),
    CHECK (num_focos = snpp + noaa20 + noaa21)
);
CREATE INDEX incendio_ubicacion ON incendio_historico USING gist (geometria);
CREATE INDEX incendio_fechas ON incendio_historico (lote_id, inicio, fin);

CREATE TABLE foco (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lote_id bigint NOT NULL REFERENCES lote_historico,
    incendio_id uuid,
    observacion timestamptz NOT NULL,
    satelite text NOT NULL,
    geometria geometry(Point,4326) NOT NULL,
    frp_mw double precision NOT NULL,
    confianza char(1) NOT NULL,
    tipo smallint,
    nrt boolean NOT NULL,
    rol text NOT NULL CHECK (rol IN ('principal','apoyo','relleno','aislado')),
    FOREIGN KEY (lote_id, incendio_id) REFERENCES incendio_historico,
    CHECK ((rol = 'aislado') = (incendio_id IS NULL))
);
CREATE INDEX foco_ubicacion ON foco USING gist (geometria);
CREATE INDEX foco_incendio ON foco (lote_id, incendio_id, observacion);
