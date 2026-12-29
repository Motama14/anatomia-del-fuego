"""Copias locales con el recuento de filas de la misma instantánea que pg_dump."""
import argparse
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg import sql

from .base import RAIZ, configuracion


def recuentos(db):
    tablas = db.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1").fetchall()
    return {t: db.execute(sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(t))).fetchone()[0]
            for (t,) in tablas}


def ejecutar(programa, conf, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PGPASSWORD=conf["password"], PGSSLMODE=conf.get("sslmode", "prefer"))
    if "sslrootcert" in conf:
        env["PGSSLROOTCERT"] = conf["sslrootcert"]
    subprocess.run([programa, "--no-password", "-h", conf["host"], "-p", str(conf["port"]),
                    "-U", conf["user"], "-d", conf["dbname"], *args], env=env, check=True)


def sha256(archivo):
    h = hashlib.sha256()
    with archivo.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def copia():
    conf = configuracion()
    destino = RAIZ / "copias" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destino.mkdir(parents=True)
    archivo = destino / "fuego.dump"
    with psycopg.connect(**conf) as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        snap = db.execute("SELECT pg_export_snapshot()").fetchone()[0]
        filas = recuentos(db)
        ejecutar("pg_dump", conf, "-Fc", "--snapshot", snap, "-f", str(archivo))
    meta = dict(sha256=sha256(archivo), filas=filas)
    archivo.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(archivo.relative_to(RAIZ))
    return archivo


def restaurar(archivo):
    if os.getenv("POSTGRES_HOST", "localhost") not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Solo se restaura en una instancia local")
    if any(os.getenv(v) for v in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")):
        raise ValueError("Quita los redireccionamientos de libpq antes de restaurar")
    conf = dict(configuracion(), host="127.0.0.1", dbname="postgres")
    meta = json.loads(archivo.with_suffix(".json").read_bytes())
    if sha256(archivo) != meta["sha256"]:
        raise ValueError("La copia ha cambiado")
    nombre = datetime.now(timezone.utc).strftime("fuego_restaurada_%Y%m%d_%H%M%S%f")
    with psycopg.connect(**conf, autocommit=True) as db:
        local, rds = db.execute("""SELECT inet_server_addr() = inet '127.0.0.1',
                                      current_setting('rds.force_ssl', true)""").fetchone()
        if not local or rds is not None:
            raise ValueError("Servidor no local o RDS")
        db.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(nombre)))
    conf["dbname"] = nombre
    ejecutar("pg_restore", conf, "--single-transaction", "--no-owner", "--no-acl", str(archivo))
    with psycopg.connect(**conf) as db:
        filas = recuentos(db)
    if filas != meta["filas"]:
        raise ValueError(f"Hay diferencias en {nombre}. Revisa la copia antes de usarla")
    print(nombre, "verificada.", len(filas), "tablas con recuentos idénticos.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    comandos = parser.add_subparsers(dest="accion", required=True)
    comandos.add_parser("crear")
    comandos.add_parser("restaurar").add_argument("archivo", type=Path)
    opciones = parser.parse_args()
    if opciones.accion == "crear":
        copia()
    else:
        restaurar(opciones.archivo)
