# -*- coding: utf-8 -*-
import datetime as dt
import unittest

import precios_resumen as P

HOY = dt.date(2026, 10, 14)


def fila(id_, carta, actual, tcg, tipo="Normal", juego="Riftbound", set_="Origins"):
    dif = tcg - actual
    return {"id": str(id_), "carta": carta, "juego": juego, "tipo": tipo, "set": set_,
            "precio_actual": actual, "precio_tcgplayer": tcg, "diferencia": dif,
            "pct": round(dif * 100 / actual) if actual else 0,
            "estado": "subio" if dif > 0 else "bajo"}


class TestPreventa(unittest.TestCase):
    def test_futuro(self):
        self.assertTrue(P.es_preventa("2026-10-30T00:00:00", HOY))

    def test_hace_3_dias(self):
        self.assertTrue(P.es_preventa("2026-10-11T00:00:00", HOY))

    def test_hace_10_dias(self):
        self.assertFalse(P.es_preventa("2026-10-04T00:00:00", HOY))

    def test_sin_fecha(self):
        self.assertFalse(P.es_preventa(None, HOY))


class TestRarezas(unittest.TestCase):
    def test_caida_fuerte_con_stock(self):
        r = P.rarezas([fila(1, "Stacked Deck", 4400, 400)], {"1": [4, None]}, {}, HOY)
        self.assertEqual([x["tipo"] for x in r], ["caida"])

    def test_caida_fuerte_sin_stock_no_es_rareza(self):
        self.assertEqual(P.rarezas([fila(1, "X", 4400, 400)], {"1": [0, None]}, {}, HOY), [])

    def test_caida_del_50_no_es_rareza(self):
        self.assertEqual(P.rarezas([fila(1, "X", 1000, 500)], {"1": [3, None]}, {}, HOY), [])

    def test_piso_se_agrupa(self):
        filas = [fila(i, "C%d" % i, 100, 5000 * i) for i in range(1, 8)]
        r = P.rarezas(filas, {}, {}, HOY)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["cantidad"], 7)
        self.assertEqual(len(r[0]["ejemplos"]), 5)

    def test_preventa_por_set(self):
        filas = [fila(1, "A", 300, 500, set_="OP18: X"), fila(2, "B", 300, 600, set_="OP18: X")]
        r = P.rarezas(filas, {}, {"OP18: X": "2026-10-30T00:00:00"}, HOY)
        self.assertEqual(r[0]["tipo"], "preventa")
        self.assertEqual(r[0]["cantidad"], 2)


class TestCandidatos(unittest.TestCase):
    def test_top_por_impacto_y_caras(self):
        filas = [fila(i, "C%d" % i, 1000, 1000 + i * 100) for i in range(1, 16)]
        filas.append(fila(99, "Cara", 100, 500000))
        stock = {str(i): [1, None] for i in range(1, 16)}
        ids = [c["id"] for c in P.candidatos_vivo(filas, stock)]
        self.assertEqual(len(ids), 11)          # 10 de mayor impacto + la cara
        self.assertIn("99", ids)
        self.assertIn("15", ids)
        self.assertNotIn("1", ids)


class TestPrecioMercado(unittest.TestCase):
    def test_usa_tcg_si_cambio_y_el_actual_si_no(self):
        productos = [{"id": 1, "price": 1000}, {"id": 2, "price": 2000}, {"id": 3, "price": 3000}]
        stock = {"1": [1, None], "2": [2, None], "3": [0, None]}
        m = P.precio_mercado([fila(1, "A", 1000, 1500)], productos, stock)
        self.assertEqual(m, {"1": 1500, "2": 2000})   # la 3 no tiene stock


class TestResumir(unittest.TestCase):
    def test_neto_y_listas(self):
        filas = [fila(1, "Sube", 1000, 2000), fila(2, "Baja", 2000, 1500),
                 fila(3, "Vitrina", 100, 9000)]
        stock = {"1": [2, None], "2": [1, None]}
        productos = [{"id": 1, "price": 1000}, {"id": 2, "price": 2000}, {"id": 3, "price": 100}]
        r = P.resumir(filas, stock, productos, {}, HOY)
        self.assertEqual(r["con_stock"]["neto"], 1500)     # +1000×2 −500×1
        self.assertEqual([x["carta"] for x in r["con_stock"]["suben"]], ["Sube"])
        self.assertEqual([x["carta"] for x in r["con_stock"]["bajan"]], ["Baja"])
        self.assertEqual(r["vitrina"][0]["carta"], "Vitrina")
        self.assertEqual(r["cambios"]["total"], 3)


class TestExtraerMarket(unittest.TestCase):
    FOIL_ONLY = [{"printingType": "Normal", "marketPrice": None, "listedMedianPrice": None},
                 {"printingType": "Foil", "marketPrice": 41.33, "listedMedianPrice": 45.0}]
    AMBAS = [{"printingType": "Normal", "marketPrice": 8.14},
             {"printingType": "Foil", "marketPrice": 12.28}]

    def test_carta_solo_foil_en_fila_normal(self):
        self.assertEqual(P.extraer_market(self.FOIL_ONLY, False), 41.33)

    def test_fila_normal_usa_normal(self):
        self.assertEqual(P.extraer_market(self.AMBAS, False), 8.14)

    def test_fila_foil_usa_foil(self):
        self.assertEqual(P.extraer_market(self.AMBAS, True), 12.28)

    def test_sin_datos(self):
        self.assertIsNone(P.extraer_market(None, False))


class TestGrupoDeSet(unittest.TestCase):
    GS = [{"groupId": 1, "name": "Origins", "publishedOn": "2025-10-31T00:00:00"},
          {"groupId": 2, "name": "Origins: Proving Grounds", "publishedOn": "2025-10-01T00:00:00"},
          {"groupId": 3, "name": "Extra Booster: Anime 25th Collection",
           "publishedOn": "2025-05-09T00:00:00"},
          {"groupId": 4, "name": "The World's Strongest Warriors",
           "publishedOn": "2026-08-28T00:00:00"}]

    def test_exacto_gana(self):
        self.assertEqual(P.grupo_de_set("Origins", self.GS)["groupId"], 1)

    def test_contenido(self):
        self.assertEqual(P.grupo_de_set("Proving Grounds", self.GS)["groupId"], 2)

    def test_quita_prefijo_de_codigo(self):
        self.assertEqual(P.grupo_de_set("OP17: The World's Strongest Warriors", self.GS)["groupId"], 4)
        self.assertEqual(P.grupo_de_set("EB02: Anime 25th Collection", self.GS)["groupId"], 3)

    def test_sin_match(self):
        self.assertIsNone(P.grupo_de_set("Nada Que Ver", self.GS))


class TestMain(unittest.TestCase):
    def test_sin_csv_borra_la_salida_vieja_y_sale_con_2(self):
        import os
        import tempfile
        d = tempfile.mkdtemp()
        salida = os.path.join(d, "precios.json")
        with open(salida, "w", encoding="utf-8") as f:
            f.write("{}")
        codigo = P.main(["--csv", os.path.join(d, "no-existe.csv"), "--salida", salida])
        self.assertEqual(codigo, 2)
        self.assertFalse(os.path.exists(salida))


if __name__ == "__main__":
    unittest.main()
