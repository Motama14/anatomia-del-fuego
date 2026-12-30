-- Ejecutar con psql -X -f y una sesión de fuego en la base fuego.
\set ON_ERROR_STOP on
\set ECHO none
\getenv carga FUEGO_CARGA_PASSWORD
\getenv lectura FUEGO_LECTURA_PASSWORD
BEGIN;
DO $$
BEGIN
    IF current_user <> 'fuego' OR current_database() <> 'fuego' THEN
        RAISE EXCEPTION 'Se requiere fuego sobre la base fuego';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='fuego_carga') THEN
        CREATE ROLE fuego_carga LOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='fuego_lectura') THEN
        CREATE ROLE fuego_lectura LOGIN;
    END IF;
END $$;
SELECT length(:'carga') > 0 AND length(:'lectura') > 0 AND :'carga' <> :'lectura' AS validas \gset
\if :validas
    SET LOCAL password_encryption = 'scram-sha-256';
    ALTER ROLE fuego_carga LOGIN PASSWORD :'carga';
    ALTER ROLE fuego_lectura LOGIN PASSWORD :'lectura';
\else
    ROLLBACK;
    \echo Se necesitan dos contraseñas distintas y no vacías.
    \quit
\endif
GRANT CONNECT ON DATABASE fuego TO fuego_carga, fuego_lectura;
REVOKE CREATE ON SCHEMA public FROM PUBLIC, fuego_carga, fuego_lectura;
GRANT USAGE ON SCHEMA public TO fuego_carga, fuego_lectura;
-- Excluye la tabla interna de Flyway y objetos de extensiones como spatial_ref_sys.
DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables
             WHERE schemaname='public' AND tableowner=current_user
               AND tablename <> 'flyway_schema_history'
               AND NOT EXISTS (SELECT FROM pg_depend d WHERE d.deptype='e' AND
                 d.classid='pg_class'::regclass AND d.objid=format('public.%I',tablename)::regclass)
    LOOP
        EXECUTE format('GRANT SELECT ON public.%I TO fuego_lectura',t.tablename);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO fuego_carga',t.tablename);
    END LOOP;
END $$;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO fuego_carga;
ALTER DEFAULT PRIVILEGES FOR ROLE fuego IN SCHEMA public GRANT SELECT ON TABLES TO fuego_lectura;
ALTER DEFAULT PRIVILEGES FOR ROLE fuego IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO fuego_carga;
ALTER DEFAULT PRIVILEGES FOR ROLE fuego IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO fuego_carga;
COMMIT;
