"""Ejecutar desde la raíz con python -m datos.historico."""
import argparse
import json
from pathlib import Path

from .agrupacion import agrupar
from .exportar import exportar
from .lectura import leer

RAIZ = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description="Genera el histórico offline de FIRMS VIIRS.")
    parser.add_argument("--entrada", type=Path, default=RAIZ / "datos" / "VIIRS")
    parser.add_argument("--salida", type=Path, default=RAIZ / "datos" / "salida")
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    parser.add_argument("--postgis", action="store_true", help="Importa también en el esquema de Flyway")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    for campo in ("radio_m", "ventana_h", "celda_persistencia_m", "dias_persistencia_anual"):
        if config[campo] <= 0:
            parser.error(f"{campo} debe ser positivo")
    focos, archivos, bajas = leer(args.entrada, config)
    print(f"{len(focos)} focos tras filtrar. Agrupando…", flush=True)
    grupos, coincidencias = agrupar(focos, config)
    resumen = exportar(args.salida, focos, grupos, coincidencias, config, archivos, bajas)
    print(f"{resumen['incendiosProbables']} incendios probables en {args.salida}")
    if args.postgis:
        from .postgis import cargar
        cargar(args.salida)


if __name__ == "__main__":
    main()
