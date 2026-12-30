CREATE TABLE incendio_municipio (
    ejecucion_id bigint NOT NULL,
    incendio_id uuid NOT NULL,
    codigo_ine text NOT NULL REFERENCES municipio,
    num_focos integer NOT NULL CHECK (num_focos > 0),
    principal boolean NOT NULL,
    por_proximidad integer NOT NULL DEFAULT 0 CHECK (por_proximidad BETWEEN 0 AND num_focos),
    PRIMARY KEY (ejecucion_id, incendio_id, codigo_ine),
    FOREIGN KEY (ejecucion_id, incendio_id) REFERENCES incendio_validado
);
CREATE UNIQUE INDEX principal_incendio ON incendio_municipio(ejecucion_id, incendio_id) WHERE principal;
CREATE INDEX recurrencia_ine ON incendio_municipio(codigo_ine, ejecucion_id, incendio_id);
