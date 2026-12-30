"""Operaciones de comprobación. Los secretos se leen del entorno, nunca de argumentos."""
import argparse
import os
import secrets
from pathlib import Path

import psycopg

RAIZ = Path(__file__).resolve().parents[2]


def configuracion():
    host = os.getenv("POSTGRES_HOST", "localhost")
    conf = dict(host=host, port=int(os.getenv("POSTGRES_PORT", "5432")),
                dbname=os.getenv("POSTGRES_DB", "fuego"), user=os.getenv("POSTGRES_USER", "fuego"),
                password=os.environ["POSTGRES_PASSWORD"], connect_timeout=10)
    if host not in ("localhost", "127.0.0.1", "::1"):
        if (os.getenv("PGSSLMODE") != "verify-full" or
                not Path(os.environ.get("PGSSLROOTCERT", "")).is_file()):
            raise ValueError("Configura PGSSLMODE=verify-full y PGSSLROOTCERT antes de conectar")
        conf.update(sslmode="verify-full", sslrootcert=os.environ["PGSSLROOTCERT"])
    return conf


def comprobar_rds():
    conf = configuracion()
    if not conf["host"].endswith(".rds.amazonaws.com") or conf["port"] != 5432:
        raise ValueError("Se necesita el nombre DNS de RDS y el puerto 5432")
    with psycopg.connect(**conf) as db:
        fila = db.execute("""SELECT current_database(), current_setting('server_version_num')::int/10000,
            current_setting('rds.force_ssl'), (SELECT default_version FROM pg_available_extensions
            WHERE name='postgis'), (SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())""").fetchone()
        if (fila[:2] != ("fuego", 17) or fila[2] not in ("on", "1") or not fila[3] or
                not fila[3].startswith("3.") or not fila[4]):
            raise ValueError("Revisa base, versión, PostGIS o rds.force_ssl")
    # Un valor aleatorio desechable evita que libpq herede una credencial real
    # de PGPASSWORD o del fichero de contraseñas en esta comprobación sin TLS.
    sin_tls = dict(conf, sslmode="disable", gssencmode="disable", password=secrets.token_urlsafe(32))
    try:
        with psycopg.connect(**sin_tls):
            raise ValueError("Conexión sin TLS aceptada")
    except psycopg.OperationalError as e:
        if not any(t in str(e).lower() for t in ("no encryption", "ssl off", "ssl required")):
            raise ValueError("No se pudo demostrar el rechazo de conexiones sin TLS") from None
    print("RDS PostgreSQL 17, fuego, TLS verificado, conexión sin TLS rechazada, PostGIS disponible", fila[3])


def permisos():
    for usuario, variable, prueba in (
        ("fuego_lectura", "FUEGO_LECTURA_PASSWORD", "UPDATE lote_historico SET activo=false WHERE false"),
        ("fuego_carga", "FUEGO_CARGA_PASSWORD", "CREATE TABLE public.comprobar_permisos (id integer)"),
    ):
        with psycopg.connect(**dict(configuracion(), user=usuario, password=os.environ[variable])) as db:
            db.execute("SELECT id FROM lote_historico LIMIT 1")
            try:
                db.execute(prueba)
            except psycopg.errors.InsufficientPrivilege:
                print(usuario, "lectura permitida, operación prohibida rechazada")
            else:
                raise ValueError("Privilegios excesivos en " + usuario)
            finally:
                db.rollback()


def inventario():
    with psycopg.connect(**configuracion()) as db:
        n = db.execute("""SELECT (SELECT count(*) FROM lote_historico WHERE activo),
            (SELECT count(*) FROM incendio_historico i JOIN lote_historico l ON i.lote_id=l.id WHERE l.activo),
            (SELECT count(*) FROM ejecucion_validacion e JOIN lote_historico l ON e.lote_id=l.id
             WHERE e.activa AND l.activo), pg_database_size(current_database())""").fetchone()
        if n[:3] != (1, 28908, 4):
            raise ValueError(f"El lote activo no cuadra. Lotes, grupos y ejecuciones {n[:3]}")
        print("Un lote, 28.908 grupos, cuatro ejecuciones activas.", n[3], "bytes.")
        if n[3] > 10_000_000_000:
            print("AVISO. Base superior a 10 GB.")


if __name__ == "__main__":
    tareas = {"rds": comprobar_rds, "permisos": permisos, "inventario": inventario}
    parser = argparse.ArgumentParser()
    parser.add_argument("tarea", choices=tareas)
    try:
        tareas[parser.parse_args().tarea]()
    except psycopg.OperationalError:
        raise SystemExit("Sin conexión. Revisa las variables, los certificados y las reglas de entrada.") from None
