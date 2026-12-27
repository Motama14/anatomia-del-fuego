-- Los identificadores de grupo pueden repetirse entre series y entre modelos.
-- El catálogo original conserva sus restricciones y todos sus registros.
CREATE TABLE ejecucion_validacion (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lote_id bigint NOT NULL REFERENCES lote_historico,
    modelo text NOT NULL CHECK (modelo IN ('original','ajustado')),
    serie text NOT NULL CHECK (serie IN ('todos','snpp')),
    parametros jsonb NOT NULL,
    version_codigo text NOT NULL,
    fecha timestamptz NOT NULL DEFAULT now(),
    huella text UNIQUE NOT NULL,
    activa boolean NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX validacion_publicada ON ejecucion_validacion(lote_id, modelo, serie) WHERE activa;

CREATE TABLE incendio_referencia (
    conjunto text NOT NULL,
    clave text NOT NULL,
    fuente text NOT NULL,
    id_original text NOT NULL,
    inicio date NOT NULL,
    fin date NOT NULL CHECK (fin >= inicio),
    precision_fecha text NOT NULL CHECK (precision_fecha IN ('dia','mes','anio')),
    superficie_ha double precision NOT NULL CHECK (superficie_ha >= 0),
    evaluable_todos boolean NOT NULL,
    evaluable_snpp boolean NOT NULL,
    geom geometry(Geometry,25830) NOT NULL,
    PRIMARY KEY (conjunto, clave),
    UNIQUE (conjunto, fuente, id_original)
);
CREATE INDEX referencia_espacial ON incendio_referencia USING gist (geom);

CREATE TABLE incendio_validado (
    ejecucion_id bigint NOT NULL REFERENCES ejecucion_validacion,
    incendio_id uuid NOT NULL,
    estado text NOT NULL CHECK (estado IN ('confirmado','descartado','posible_quema','probable')),
    fuentes_confirmacion text[] NOT NULL,
    distancia_min_m double precision,
    ficha jsonb NOT NULL,
    PRIMARY KEY (ejecucion_id,incendio_id)
);

CREATE TABLE coincidencia (
    ejecucion_id bigint NOT NULL,
    conjunto text NOT NULL,
    referencia_id text NOT NULL,
    incendio_id uuid NOT NULL,
    desplazamiento smallint NOT NULL CHECK (desplazamiento IN (-1,0,1)),
    distancia_m double precision NOT NULL CHECK (distancia_m >= 0),
    PRIMARY KEY (ejecucion_id,referencia_id,incendio_id,desplazamiento),
    FOREIGN KEY (ejecucion_id,incendio_id) REFERENCES incendio_validado,
    FOREIGN KEY (conjunto,referencia_id) REFERENCES incendio_referencia
);
CREATE TABLE metrica_validacion (
    ejecucion_id bigint NOT NULL REFERENCES ejecucion_validacion,
    fuente text NOT NULL,
    escala text NOT NULL,
    periodo text NOT NULL,
    provisional boolean NOT NULL,
    tramo_ha text NOT NULL,
    casos integer NOT NULL,
    aciertos integer NOT NULL,
    cobertura_pct double precision,
    ic95_inf_pct double precision,
    ic95_sup_pct double precision,
    menos integer NOT NULL,
    mas integer NOT NULL,
    azar_pct double precision,
    partidos integer NOT NULL,
    grupos_detectados integer NOT NULL,
    fusionados integer NOT NULL,
    fusionados_pct double precision,
    poco_fiable boolean NOT NULL,
    PRIMARY KEY (ejecucion_id,fuente,escala,periodo,provisional,tramo_ha)
);
