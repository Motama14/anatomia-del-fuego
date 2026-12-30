import csv
import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from datos.historico.agrupacion import agrupar
from datos.historico.exportar import exportar, ficha
from datos.historico.lectura import Foco, depurar, leer, tiempo

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "historico/config.json").read_bytes())
INICIO = tiempo("2020-01-01", "0000")


def punto(x, minuto=0, sat="S-NPP"):
    return Foco(INICIO + minuto, sat, -3.0, 40.0, x, 0, 5, "n", 0, False)


class HistoricoTest(unittest.TestCase):
    def test_limites_inclusivos_y_cadena(self):
        focos = [punto(0), punto(1500, 2880), punto(3000, 5760),
                 punto(4501, 5760), punto(3000, 8641)]
        grupos, _ = agrupar(focos, CONFIG)
        self.assertEqual(grupos, [[0, 1, 2]])

    def test_noaa_no_une_dos_incendios_snpp(self):
        focos = [punto(0), punto(100), punto(2500), punto(2600),
                 punto(1000, 1, "NOAA-20"), punto(1700, 1, "NOAA-21")]
        grupos, apoyos = agrupar(focos, CONFIG)
        self.assertEqual(grupos, [[0, 1, 4], [2, 3, 5]])
        self.assertEqual(apoyos, {4, 5})

    def test_prioridad_estable_y_relleno(self):
        focos = [punto(0), punto(100), punto(200, 1, "NOAA-21")._replace(frp=90),
                 punto(1601, 2, "NOAA-20"), punto(5000, 2, "NOAA-20"),
                 punto(5500, 3, "NOAA-21")]
        grupos, apoyos = agrupar(focos, CONFIG)
        self.assertEqual(grupos, [[0, 1, 2, 3], [4, 5]])
        principal = ficha(focos, grupos[0], apoyos)
        self.assertEqual(principal["id"], ficha(focos, [0, 1], set())["id"])
        self.assertEqual(principal["fuentePrincipal"], "S-NPP")
        self.assertEqual(principal["coincidencias"], 1)
        self.assertEqual(principal["estado"], "probable")
        self.assertEqual(ficha(focos, grupos[1], apoyos)["snpp"], 0)

    def test_persistencia_cuenta_dias_y_no_pasadas(self):
        focos = [punto(10), punto(20, 1, "NOAA-20"), punto(30, 1440),
                 punto(10, 366 * 1440), punto(5000)._replace(tipo=2),
                 punto(1000)._replace(confianza="l"), punto(1000)._replace(lon=-16, lat=28)]
        bajas = Counter()
        quedan = depurar(focos, dict(CONFIG, dias_persistencia_anual=2), bajas)
        self.assertEqual(quedan, [focos[3]])
        self.assertEqual(bajas, {"canarias": 1, "confianzaBaja": 1, "tipoNoVegetal": 1,
                                 "persistencia": 3})

    def test_archivo_prevalece_y_nrt_sin_tipo(self):
        with TemporaryDirectory() as carpeta:
            raiz = Path(carpeta)
            campos = "satellite,latitude,longitude,frp,confidence,acq_date,acq_time,version"
            prefijo = "SNPP,40,-3,10,n,2020-01-01,45,"
            (raiz / "fire_a.csv").write_text(
                campos + "\n" + prefijo + "2.0NRT\nN20,40,-3.001,22,h,2020-01-01,0100,2.0NRT\n")
            (raiz / "fire_b.csv").write_text(campos + ",type\n" + prefijo + "2,0\n")
            focos, archivos, bajas = leer(raiz, CONFIG)
            self.assertEqual(bajas["duplicados"], 1)
            self.assertFalse(focos[0].nrt)
            self.assertIsNone(focos[1].tipo)
            grupos, apoyos = agrupar(focos, CONFIG)
            resumen = exportar(raiz, focos, grupos, apoyos, CONFIG, archivos, bajas)
            self.assertEqual(resumen["snppConApoyo"], 1)
            with (raiz / "incendios.csv").open() as archivo:
                evento = next(csv.DictReader(archivo))
                self.assertEqual(evento["inicio"], "2020-01-01T00:45:00Z")
                self.assertEqual(evento["nrt"], "1")

    def test_hora_invalida(self):
        with self.assertRaises(ValueError):
            tiempo("2020-01-01", "2460")
