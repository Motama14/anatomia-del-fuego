CREATE TABLE municipio (
    codigo_ine text PRIMARY KEY CHECK (codigo_ine ~ '^[0-9]{5}$'),
    nombre text NOT NULL,
    codigo_provincia text NOT NULL CHECK (codigo_provincia = left(codigo_ine, 2)),
    provincia text NOT NULL,
    geometria geometry(MultiPolygon,4326) NOT NULL CHECK (ST_IsValid(geometria) AND NOT ST_IsEmpty(geometria)),
    superficie_ha double precision NOT NULL CHECK (superficie_ha > 0),
    superficie_forestal_ha double precision CHECK (superficie_forestal_ha >= 0)
);
CREATE INDEX municipio_geometria ON municipio USING gist (geometria);
CREATE INDEX municipio_provincia ON municipio (codigo_provincia);
