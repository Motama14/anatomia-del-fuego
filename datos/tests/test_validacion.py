import csv
import json
import unittest
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from shapely.geometry import Point, Polygon, box

from datos.historico.lectura import Foco, tiempo
from datos.historico.validacion.comun import CFG, DOC, GRAFICAS, RESULTADOS, TABLAS, guardar
from datos.historico.validacion.cruzar import asignar_estado, buscar, clasificar, cruzar, evaluable, reagrupar
from datos.historico.validacion.egif import fecha, punto
from datos.historico.validacion.metricas import medir, wilson
from datos.historico.validacion.muestra import revisar, seleccionar
from datos.historico.validacion.referencias import Referencia, normalizar

DIA = date(2020, 3, 10)
REF = Referencia("effis", "a", DIA, DIA, 31, box(-30, -30, 0, 30))
CONFIG = CFG["fuentes"]


def foco(x, dias=0, sat="S-NPP"):
    minuto = tiempo(str(DIA + timedelta(days=dias)), "1200")
    return Foco(minuto, sat, -3.0 + x/100000, 40, x, 0, 12, "n", 0, False)


def cruzados(focos, ids, ref=REF):
    return cruzar(buscar(focos, [ref], CONFIG), ids, CONFIG)


class ValidacionTest(unittest.TestCase):
    def test_interior_y_limite_estricto(self):
        pares = cruzados([foco(x) for x in (-5, 749, 750, 751)], list("abcd"))
        self.assertEqual(pares[REF.clave, 0], {"a": 0, "b": 749})

    def test_fecha_inclusiva(self):
        pares = cruzados([foco(1, d) for d in (-3, -2, 2, 3)], list("abcd"))
        self.assertEqual(set(pares[REF.clave, 0]), {"b", "c"})

    def test_mismo_foco_en_espacio_y_tiempo(self):
        self.assertFalse(cruzados([foco(800), foco(0, 7)], ["id", "id"]))

    def test_azar_no_confirma(self):
        pares = cruzados([foco(1, -30), foco(1, 30)], ["a", "b"])
        self.assertEqual(medir([REF], pares)["azar_pct"], 100)
        e = {"id":"a", "numFocos":2}
        clasificar([e], pares)
        self.assertEqual(e["estado"], "probable")

    def test_meses_naturales(self):
        r = REF._replace(fuente="esfire30", inicio=date(2020,1,1), fin=date(2020,1,31), precision="mes")
        dias = [date(2019,12,1), date(2020,2,29), date(2020,3,1), date(2019,11,30)]
        pares = cruzados([foco(-1, (d-DIA).days) for d in dias], list("abcd"), r)
        self.assertEqual(set(pares[r.clave, 0]), {"a","b"})
        self.assertEqual(set(pares[r.clave, -1]), {"c"})
        self.assertEqual(set(pares[r.clave, 1]), {"d"})

    def test_partidos_y_fusionados(self):
        pares = cruzados([foco(10), foco(20)], ["a", "b"])
        m = medir([REF], pares)
        self.assertEqual((m["aciertos"],m["partidos"],m["fusionados"]), (1,1,0))
        self.assertTrue(m["poco_fiable"])
        otra = REF._replace(original="b")
        pares[otra.clave,0] = {"a": 30}
        self.assertEqual(medir([REF,otra], pares)["fusionados"], 1)
        self.assertEqual(wilson(0,0), (None,None))

    def test_huecos(self):
        self.assertFalse(evaluable(REF, set()))
        self.assertTrue(evaluable(REF, {DIA}))
        self.assertFalse(evaluable(REF._replace(fin=DIA+timedelta(days=1)), {DIA}))
        self.assertFalse(evaluable(REF._replace(completa=False), {DIA}))

    def test_snpp_se_reagrupa_sin_apoyo(self):
        f = [foco(10), foco(11, sat="NOAA-20"), foco(9000), foco(9400)]
        p = dict(radio_m=1500, ventana_h=48)
        eventos, ids = reagrupar(f, p, "snpp")
        self.assertEqual(ids[:2], [None, None])
        self.assertEqual(eventos[0]["numFocos"], eventos[0]["snpp"])
        self.assertEqual(len(reagrupar(f, p, "todos")[0]), 2)
        self.assertEqual(len(reagrupar(f, dict(p,minimo=1), "snpp")[0]), 2)

    def test_prioridad(self):
        e = {"numFocos": 1}
        self.assertEqual(asignar_estado(e, {"effis"}, fija=True), "confirmado")
        self.assertEqual(asignar_estado(e, [], fija=True), "descartado")
        self.assertEqual(asignar_estado(e, []), "posible_quema")
        self.assertEqual(asignar_estado(dict(numFocos=2), [], "agricola"), "posible_quema")

    def test_geometria_y_repeticion(self):
        stats = Counter()
        invalida = REF._replace(original="x", geom=Polygon([(0,0),(2,2),(2,0),(0,2),(0,0)]))
        refs = list(normalizar([REF, REF, invalida], stats))
        self.assertEqual(len(refs), 2)
        self.assertEqual(stats["reparadas"], 1)
        self.assertTrue(refs[1].geom.is_valid)

    def test_partes_distintos_en_la_misma_coordenada(self):
        p = REF._replace(fuente="egif", geom=Point(0,0))
        self.assertEqual(len(list(normalizar([p,p,p._replace(original="b")], Counter()))), 2)
        self.assertEqual(cruzados([foco(1999),foco(2000)], ["a","b"], p)[p.clave,0], {"a":1999})
        self.assertEqual(fecha("2020-03-11T00:10:00"), DIA)
        nodo = ElementTree.fromstring("<p><longitud>-3</longitud><latitud>40</latitud>"
                                    "<huso>30</huso><x>500000</x><y>4427757</y></p>")
        self.assertAlmostEqual(punto(nodo).x, 500000)
        nodo.find("huso").text = "31"
        with self.assertRaises(ValueError):
            punto(nodo)

    def test_muestra_ciega_y_ponderacion_con_datos_sinteticos(self):
        eventos = [dict(id=str(i), inicio=str(DIA), fin=str(DIA), latitud=0, longitud=0,
                        numFocos=1 if i < 100 else 2) for i in range(500)]
        muestra, pesos = seleccionar(eventos, 300, CFG["semilla"])
        self.assertEqual(muestra, seleccionar(eventos[::-1], 300, CFG["semilla"])[0])
        self.assertEqual(sum(f["poblacion"] for f in pesos), 500)
        self.assertFalse({"estado","fuentesConfirmacion"} & muestra[0].keys())
        self.assertTrue(all(not r["etiqueta"] and not r["revisor"] for r in muestra))
        import random
        doble = random.Random(CFG["semilla"]+1).sample(muestra, 50)
        with TemporaryDirectory() as carpeta:
            a,b = Path(carpeta)/"a.csv",Path(carpeta)/"b.csv"
            guardar(a, [dict(r, revisor="a", etiqueta="incendio" if r["num_focos"]==1 else "otro") for r in muestra])
            guardar(b, [dict(r, revisor="b", etiqueta="otro") for r in doble])
            self.assertEqual(revisar(eventos,a,b)["fiabilidad_pct"], 20)

    @unittest.skipUnless((RESULTADOS / "control.json").exists(), "Requiere el lote local")
    def test_entregables_locales(self):
        for nombre in ("cobertura.svg","series.svg"):
            ElementTree.parse(GRAFICAS / nombre)
        for nombre in ("anual.csv", "mes_suelo.csv", "archivos.csv", "dias_sin_datos.csv",
                       "lugares_actividad.csv", "egif_provincias.csv", "ajuste_2022.csv"):
            self.assertTrue((TABLAS / nombre).is_file(), nombre)
        with (DOC / "cobertura.csv").open(encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        self.assertEqual({r["fuente"] for r in filas}, set(CONFIG))
        for r in filas:
            self.assertLessEqual(int(r["aciertos"]), int(r["casos"]))
            self.assertEqual(r["poco_fiable"], str(int(r["casos"]) < 30))
        for modelo in ("original","ajustado"):
            fichas = json.loads((RESULTADOS / f"{modelo}_snpp.json").read_bytes())
            self.assertTrue(all(e["numFocos"] == e["snpp"] for e in fichas))
            self.assertEqual(len({e["id"] for e in fichas}), len(fichas))
