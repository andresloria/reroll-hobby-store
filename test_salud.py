# -*- coding: utf-8 -*-
import unittest

import salud as S


class TestToken(unittest.TestCase):
    def test_con_ts_es_verde(self):
        self.assertEqual(S.chequear_token({"reservas": {}, "ts": 1})["nivel"], S.VERDE)

    def test_con_err_es_rojo_y_dice_el_motivo(self):
        r = S.chequear_token({"reservas": {}, "err": "github list 401"})
        self.assertEqual(r["nivel"], S.ROJO)
        self.assertIn("github list 401", r["detalle"])

    def test_sin_respuesta_es_rojo(self):
        self.assertEqual(S.chequear_token(None)["nivel"], S.ROJO)


class TestDeploy(unittest.TestCase):
    ORIGEN = {"productos": [{"id": 1}], "stock": {"1": [2, None]}}

    def test_igual_es_verde(self):
        r = S.chequear_deploy(dict(self.ORIGEN), self.ORIGEN, minutos=30)
        self.assertEqual(r["nivel"], S.VERDE)

    def test_distinto_y_reciente_es_amarillo(self):
        prod = {"productos": [{"id": 1}], "stock": {"1": [3, None]}}
        self.assertEqual(S.chequear_deploy(prod, self.ORIGEN, minutos=1)["nivel"], S.AMARILLO)

    def test_distinto_y_viejo_es_rojo(self):
        prod = {"productos": [{"id": 1}], "stock": {"1": [3, None]}}
        r = S.chequear_deploy(prod, self.ORIGEN, minutos=30)
        self.assertEqual(r["nivel"], S.ROJO)
        self.assertIn("stock", r["detalle"])

    def test_produccion_sin_respuesta_es_rojo(self):
        prod = {"productos": None, "stock": {"1": [2, None]}}
        self.assertEqual(S.chequear_deploy(prod, self.ORIGEN, minutos=30)["nivel"], S.ROJO)


class TestStock(unittest.TestCase):
    def test_null_es_rojo(self):
        r = S.chequear_stock_ilimitado({"1": [5, None], "2": [None, None]})
        self.assertEqual(r["nivel"], S.ROJO)
        self.assertIn("2", r["detalle"])

    def test_sin_null_es_verde(self):
        self.assertEqual(S.chequear_stock_ilimitado({"1": [0, None]})["nivel"], S.VERDE)

    def test_negativo_normal_es_rojo(self):
        self.assertEqual(S.chequear_stock_negativo({"1": [-1, None]})["nivel"], S.ROJO)

    def test_negativo_foil_es_rojo(self):
        self.assertEqual(S.chequear_stock_negativo({"1": [2, -1]})["nivel"], S.ROJO)

    def test_sin_negativos_es_verde(self):
        self.assertEqual(S.chequear_stock_negativo({"1": [0, 0], "2": [3, None]})["nivel"], S.VERDE)


class TestFoils(unittest.TestCase):
    def test_foil_con_stockf_null_es_rojo(self):
        r = S.chequear_foils_sin_stockf([{"id": 7, "foil": 500}], {"7": [1, None]})
        self.assertEqual(r["nivel"], S.ROJO)

    def test_foil_con_stockf_es_verde(self):
        r = S.chequear_foils_sin_stockf([{"id": 7, "foil": 500}], {"7": [1, 0]})
        self.assertEqual(r["nivel"], S.VERDE)

    def test_carta_sin_foil_no_cuenta(self):
        r = S.chequear_foils_sin_stockf([{"id": 7}], {"7": [1, None]})
        self.assertEqual(r["nivel"], S.VERDE)


if __name__ == "__main__":
    unittest.main()
