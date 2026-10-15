# -*- coding: utf-8 -*-
import os
import shutil
import tempfile
import unittest

import reportes as R

SALUD = {"rojos": 1, "amarillos": 2, "verdes": 10, "detalle": [
    {"nombre": "Token de GitHub", "nivel": "rojo", "detalle": "la API no puede leer el repo"},
    {"nombre": "Repo privado", "nivel": "amarillo", "detalle": "el repo sigue público"},
    {"nombre": "Pedidos vencidos", "nivel": "amarillo", "detalle": "1 sin resolver: R-0042 (2 días)"}]}
VENTAS = {"mes": "2026-10", "ingresos_mes": 83000, "ventas_mes": 2, "ticket_promedio": 41500,
          "ingresos_mes_anterior": 15000, "ultimos_7_dias": 60000, "caja_leida": True,
          "web": {"monto": 60000, "ventas": 1}, "directas": {"monto": 23000, "ventas": 1},
          "top_monto": [{"carta": "Ahri", "monto": 40000, "unidades": 1}],
          "pedidos": {"pendientes": 1, "vencidos": ["R-0042"], "rechazados": 0, "confirmados": 2},
          "sin_anotar": [{"id": "R-0041", "monto": 5000}]}
PRECIOS = {"cambios": {"total": 300}, "con_stock": {"total": 20, "neto": -114300},
           "rarezas": [], "verificar": [], "precio_mercado": {"803": 15000}}
INV = {"valor": 1935500, "unidades": 5757, "unidades_foil": 497}


class TestFormato(unittest.TestCase):
    def test_fmt(self):
        self.assertEqual(R.fmt(1935500), "₡1.935.500")
        self.assertEqual(R.fmt(-114300, signo=True), "-₡114.300")
        self.assertEqual(R.fmt(6000, signo=True), "+₡6.000")

    def test_fecha_larga(self):
        self.assertEqual(R.fecha_larga("2026-09-03"), "3 de setiembre de 2026")


class TestInventario(unittest.TestCase):
    def test_igual_que_el_panel(self):
        inv = R.inventario([{"id": 1, "price": 1000, "foil": 3000}, {"id": 2, "price": 500}],
                           {"1": [2, 1], "2": [3, None]})
        self.assertEqual(inv, {"valor": 3500, "unidades": 5, "unidades_foil": 1})


class TestArchivos(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def escribir(self, nombre, contenido):
        with open(os.path.join(self.dir, nombre), "w", encoding="utf-8") as f:
            f.write(contenido)

    def test_primer_reporte_del_dia(self):
        self.assertEqual(R.nombre_base(self.dir, "2026-10-14", "1530"), "2026-10-14")

    def test_segundo_reporte_del_dia_no_pisa(self):
        self.escribir("2026-10-14.json", "{}")
        self.assertEqual(R.nombre_base(self.dir, "2026-10-14", "1530"), "2026-10-14_1530")

    def test_sin_reportes_no_hay_anterior(self):
        self.assertIsNone(R.reporte_anterior(self.dir, "2026-10-14"))

    def test_anterior_es_el_mas_reciente(self):
        self.escribir("2026-10-01.json", '{"fecha": "2026-10-01"}')
        self.escribir("2026-10-07.json", '{"fecha": "2026-10-07"}')
        self.escribir("ventas-2026-10-13.json", "[]")
        self.assertEqual(R.reporte_anterior(self.dir, "2026-10-14")["fecha"], "2026-10-07")

    def test_mismo_dia_el_anterior_es_el_primero(self):
        self.escribir("2026-10-14.json", '{"fecha": "2026-10-14"}')
        self.assertEqual(R.reporte_anterior(self.dir, "2026-10-14_1530")["fecha"], "2026-10-14")

    def test_salta_un_json_corrupto(self):
        self.escribir("2026-10-01.json", '{"fecha": "2026-10-01"}')
        self.escribir("2026-10-07.json", "{roto")
        self.assertEqual(R.reporte_anterior(self.dir, "2026-10-14")["fecha"], "2026-10-01")


class TestAtencion(unittest.TestCase):
    def test_orden(self):
        a = R.atencion(R.armar("2026-10-14", SALUD, PRECIOS, VENTAS, INV))
        self.assertTrue(a[0].startswith("🔴 Token de GitHub"))
        self.assertIn("R-0041", a[1])
        self.assertIn("esperando que los confirmés", a[2])
        self.assertIn("vencido", a[3])
        self.assertIn("Precios", a[4])
        self.assertIn("Repo privado", a[5])
        self.assertEqual(len(a), 6)      # «Pedidos vencidos» de salud no se repite

    def test_todo_en_orden(self):
        sano = {"rojos": 0, "amarillos": 0, "verdes": 13, "detalle": []}
        v = dict(VENTAS, sin_anotar=[],
                 pedidos={"pendientes": 0, "vencidos": [], "rechazados": 0, "confirmados": 0})
        p = dict(PRECIOS, con_stock={"total": 0, "neto": 0})
        self.assertEqual(R.atencion(R.armar("2026-10-14", sano, p, v, INV)), ["✅ Todo en orden"])

    def test_agente_que_fallo(self):
        a = R.atencion(R.armar("2026-10-14", None, PRECIOS, VENTAS, INV))
        self.assertTrue(any("salud" in x for x in a))


class TestCompararYRender(unittest.TestCase):
    def test_primer_reporte(self):
        rep = R.armar("2026-10-14", SALUD, PRECIOS, VENTAS, INV)
        md = R.render_md(rep, R.comparar(rep, None), {})
        self.assertIn("# Reporte Reroll — 14 de octubre de 2026", md)
        self.assertIn("Este es el primer reporte", md)

    def test_compara_inventario_ingresos_y_precios(self):
        ant = {"fecha": "2026-10-07", "inventario": {"valor": 2047100},
               "ventas": {"mes": "2026-10", "ingresos_mes": 40000},
               "precio_mercado": {"803": 22000}}
        rep = R.armar("2026-10-14", SALUD, PRECIOS, VENTAS, INV)
        c = R.comparar(rep, ant)
        self.assertEqual(c["inventario"], (2047100, 1935500))
        self.assertEqual(c["ingresos_mes"], (40000, 83000))
        self.assertEqual(c["precios"], [("803", 22000, 15000)])
        md = R.render_md(rep, c, {"803": "Rengar, Trophy Hunter"})
        self.assertIn("Rengar, Trophy Hunter ₡22.000 → ₡15.000", md)
        self.assertIn("7 de octubre de 2026", md)

    def test_otro_mes_no_compara_ingresos(self):
        ant = {"fecha": "2026-09-28", "inventario": {"valor": 1},
               "ventas": {"mes": "2026-09", "ingresos_mes": 1}}
        rep = R.armar("2026-10-14", SALUD, PRECIOS, VENTAS, INV)
        self.assertNotIn("ingresos_mes", R.comparar(rep, ant))

    def test_sin_caja_lo_avisa(self):
        rep = R.armar("2026-10-14", SALUD, PRECIOS, dict(VENTAS, caja_leida=False), INV)
        self.assertIn("No se pudo leer la caja", R.render_md(rep, None, {}))


if __name__ == "__main__":
    unittest.main()
