import argparse
import json

from .comun import RESULTADOS
from .ejecutar import ejecutar, huella
from .informe import generar


def main():
    parser = argparse.ArgumentParser(description="Valida el histórico con las referencias locales.")
    parser.add_argument("--solo-informe", action="store_true", help="Reutiliza cruces y parámetros ya calculados")
    parser.add_argument("--revisiones", nargs=2, metavar=("PRINCIPAL", "DOBLE"))
    parser.add_argument("--postgis", action="store_true", help="Publica en la base configurada tras generar las tablas")
    args = parser.parse_args()
    if not args.solo_informe:
        ejecutar()
    if huella() != json.loads((RESULTADOS / "control.json").read_bytes())["huella"]:
        parser.error("El lote ha cambiado. Repite la validación completa.")
    generar(args.revisiones)
    if args.postgis:
        from .postgis import publicar
        publicar()


if __name__ == "__main__":
    main()
