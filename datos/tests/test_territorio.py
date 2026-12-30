import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory

import numpy as np
import shapely as geo

from datos.historico.validacion import territorio
from datos.historico.validacion.asignaciones import verificar
from datos.historico.validacion.comun import guardar
from datos.historico.validacion.suelos import edicion, mayoria, por_grupo, sumar, CLASES
from datos.historico.validacion.muestra import seleccionar
from datos.comun.archivos import verificar as verificar_copia
from datos.comun.copias import restaurar


class TerritorioTest(unittest.TestCase):
    def test_edicion_segun_inicio_del_grupo_y_empates(self):
        self.assertEqual(edicion("2017-12-31"), 2012)
        self.assertEqual(edicion("2018-01-01"), 2018)
        self.assertEqual(mayoria({}), "no_disponible")
        eventos = [dict(id="f", inicio="2017-12-31"), dict(id="g", inicio="2018-01-01")]
        clases = {2012: {0: "urbano", 1: "forestal"}, 2018: {2: "otro", 3: "agricola", 4: "agricola"}}
        self.assertEqual(por_grupo(eventos, ["f", "f", "g", "g", "g"], clases),
                         {"f": "mixto", "g": "agricola"})

    def test_suelo_por_area_y_no_por_centroide(self):
        puntos = np.array([[0., 0.]])
        circulos = geo.buffer(geo.points(puntos), 190, quad_segs=32)
        parcelas = np.array([geo.box(-190,-190,-10,190), geo.box(-10,-190,10,190), geo.box(10,-190,190,190)])
        areas = np.zeros((1, len(CLASES)))
        sumar(parcelas, np.array([0,1,0]), geo.STRtree(circulos), puntos, circulos, areas)
        self.assertGreater(areas[0,0], areas[0,1])
        self.assertAlmostEqual(areas.sum(), circulos[0].area, places=4)

    def test_frontera_y_costa_con_umbral_estricto(self):
        recintos = np.array([geo.box(0,0,10,10), geo.box(10,0,20,10)])
        puntos = geo.points([(10,5), (21,5), (1020,5), (9,5)])
        self.assertEqual(territorio.localizar(puntos, recintos, ["49001","37001"]),
                         [("37001",False), ("37001",True), ("",False), ("49001",False)])

    def test_dos_provincias_desempate_y_foco_sin_municipio(self):
        eventos = [dict(id="f", longitud=2, latitud=0), dict(id="g", longitud=3, latitud=0)]
        with TemporaryDirectory() as carpeta, patch.object(territorio, "FOCOS", Path(carpeta)/"p.csv"):
            guardar(territorio.FOCOS, (dict(longitud=i, latitud=0, codigo_ine=c, proximidad=0,
                    municipio=c, provincia=c[:2]) for i,c in enumerate(["37001", "49001", ""], 1)))
            relaciones = list(territorio.relacionar(eventos, ["f","f","g"]))
        self.assertEqual(len(relaciones), 2)
        self.assertEqual(eventos[0]["codigoMunicipioPrincipal"], "49001")
        self.assertEqual(eventos[0]["provincias"], ["37","49"])
        self.assertIsNone(eventos[1]["municipioPrincipal"])

    def test_asignaciones_inconsistentes(self):
        with self.assertRaises(ValueError):
            verificar([dict(id="a",numFocos=2)], None, ["a", ""])

    def test_muestra_sin_descartados(self):
        eventos = [dict(id=str(i), inicio="2020-01-01", fin="2020-01-01", numFocos=2,
                   latitud=1, longitud=1, estado="probable" if i else "descartado") for i in range(11)]
        muestra, pesos = seleccionar(eventos, 10, 4)
        self.assertNotIn("0", [r["id"] for r in muestra])
        self.assertEqual(sum(p["poblacion"] for p in pesos), 10)

    def test_usos_minoritarios_conservan_periodo_y_pesos(self):
        eventos = [dict(id=str(i), inicio=str(anio)+"-06-01", fin=str(anio)+"-06-02", numFocos=1,
                       latitud=1, longitud=1, suelo="forestal" if i % 10 else "otro")
                   for i, anio in enumerate([2017]*30 + [2020]*30)]
        muestra, pesos = seleccionar(eventos, 12, 4)
        self.assertEqual(len(muestra), 12)
        self.assertEqual(len(pesos), 2)
        self.assertTrue(all(p["usos_incluidos"] == "forestal|otro" and p["peso"] == 5 for p in pesos))
        self.assertEqual(muestra, seleccionar(eventos[::-1], 12, 4)[0])

    def test_copia_rechaza_destino_externo_y_manifiesto_trucado(self):
        with patch.dict("os.environ", POSTGRES_HOST="base.remota.invalid"):
            with self.assertRaises(ValueError):
                restaurar(Path("inexistente"))
        with TemporaryDirectory() as ruta:
            f = Path(ruta)/"SHA256SUMS"
            f.write_text("0" * 64 + "  originales/../../fuera")
            with self.assertRaises(ValueError):
                verificar_copia(Path(ruta), f)
