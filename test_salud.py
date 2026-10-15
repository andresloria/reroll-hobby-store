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


class TestPedidosVencidos(unittest.TestCase):
    H = 3600 * 1000

    def test_47h_no_esta_vencido(self):
        r = S.chequear_pedidos_vencidos([{"id": "R-1", "estado": "pendiente", "ts": 0}],
                                        ahora_ms=47 * self.H)
        self.assertEqual(r["nivel"], S.VERDE)

    def test_49h_esta_vencido(self):
        r = S.chequear_pedidos_vencidos([{"id": "R-1", "estado": "pendiente", "ts": 0}],
                                        ahora_ms=49 * self.H)
        self.assertEqual(r["nivel"], S.AMARILLO)
        self.assertIn("R-1", r["detalle"])

    def test_confirmado_viejo_no_cuenta(self):
        r = S.chequear_pedidos_vencidos([{"id": "R-1", "estado": "confirmado", "ts": 0}],
                                        ahora_ms=999 * self.H)
        self.assertEqual(r["nivel"], S.VERDE)


class TestCacheBusting(unittest.TestCase):
    IDX = '<link href="css/styles.css?v=79"><script src="js/app.js?v=79"></script>'
    FICHA = '<script src="../js/carta.js?v=8"></script>'

    def test_alineado_es_verde(self):
        r = S.chequear_cache_busting(self.IDX, self.IDX, 8, self.FICHA)
        self.assertEqual(r["nivel"], S.VERDE)

    def test_index_y_juego_distintos_es_amarillo(self):
        juego = self.IDX.replace("79", "78")
        r = S.chequear_cache_busting(self.IDX, juego, 8, self.FICHA)
        self.assertEqual(r["nivel"], S.AMARILLO)

    def test_carta_js_desalineado_es_amarillo(self):
        r = S.chequear_cache_busting(self.IDX, self.IDX, 9, self.FICHA)
        self.assertEqual(r["nivel"], S.AMARILLO)
        self.assertIn("CARTA_JS_V", r["detalle"])


class TestCobertura(unittest.TestCase):
    def test_completa_es_verde(self):
        r = S.chequear_cobertura([{"id": 1}], {"1": {"slug": "x"}}, {"1": [0, None]})
        self.assertEqual(r["nivel"], S.VERDE)

    def test_sin_ficha_es_amarillo(self):
        r = S.chequear_cobertura([{"id": 1}], {}, {"1": [0, None]})
        self.assertEqual(r["nivel"], S.AMARILLO)
        self.assertIn("sin ficha", r["detalle"])

    def test_huerfana_es_amarillo(self):
        r = S.chequear_cobertura([{"id": 1}], {"1": {}}, {"1": [0, None], "9": [1, None]})
        self.assertEqual(r["nivel"], S.AMARILLO)
        self.assertIn("huérfanas", r["detalle"])


class TestProductosSinStock(unittest.TestCase):
    def test_con_campo_stock_es_amarillo(self):
        self.assertEqual(S.chequear_productos_sin_stock([{"id": 1, "stock": 3}])["nivel"], S.AMARILLO)

    def test_sin_campo_es_verde(self):
        self.assertEqual(S.chequear_productos_sin_stock([{"id": 1}])["nivel"], S.VERDE)


class TestPaginas(unittest.TestCase):
    OK = {"Inicio": 200, "Catálogo": 200, "Panel": 200, "Ficha": 200,
          "Sitemap": 200, "Robots": 200, "404": 404}

    def test_todas_bien_es_verde(self):
        self.assertEqual(S.chequear_paginas(dict(self.OK))["nivel"], S.VERDE)

    def test_panel_caido_es_amarillo(self):
        self.assertEqual(S.chequear_paginas(dict(self.OK, Panel=500))["nivel"], S.AMARILLO)

    def test_inicio_caido_es_rojo(self):
        self.assertEqual(S.chequear_paginas(dict(self.OK, Inicio=0))["nivel"], S.ROJO)

    def test_404_que_devuelve_200_es_amarillo(self):
        r = S.chequear_paginas(dict(self.OK, **{"404": 200}))
        self.assertEqual(r["nivel"], S.AMARILLO)


class TestPreciosEIds(unittest.TestCase):
    def test_precio_cero_es_amarillo(self):
        self.assertEqual(S.chequear_precios([{"id": 1, "price": 0}])["nivel"], S.AMARILLO)

    def test_foil_cero_es_amarillo(self):
        r = S.chequear_precios([{"id": 1, "price": 100, "foil": 0}])
        self.assertEqual(r["nivel"], S.AMARILLO)

    def test_precios_bien_es_verde(self):
        r = S.chequear_precios([{"id": 1, "price": 100, "foil": 200}])
        self.assertEqual(r["nivel"], S.VERDE)

    def test_ids_repetidos_es_amarillo(self):
        self.assertEqual(S.chequear_ids([{"id": 1}, {"id": 1}])["nivel"], S.AMARILLO)

    def test_ids_unicos_es_verde(self):
        self.assertEqual(S.chequear_ids([{"id": 1}, {"id": 2}])["nivel"], S.VERDE)


class TestRepo(unittest.TestCase):
    def test_404_es_privado(self):
        self.assertEqual(S.chequear_repo_privado(404, None)["nivel"], S.VERDE)

    def test_publico_es_amarillo(self):
        r = S.chequear_repo_privado(200, {"private": False})
        self.assertEqual(r["nivel"], S.AMARILLO)

    def test_sin_respuesta_es_amarillo(self):
        self.assertEqual(S.chequear_repo_privado(0, None)["nivel"], S.AMARILLO)


class TestCorrer(unittest.TestCase):
    def datos(self, **cambios):
        d = {
            "reservas": {"reservas": {}, "ts": 1},
            "prod": {"productos": [{"id": 1, "price": 100}], "stock": {"1": [2, None]}},
            "origen": {"productos": [{"id": 1, "price": 100}], "stock": {"1": [2, None]}},
            "minutos_commit": 30,
            "productos": [{"id": 1, "price": 100}],
            "stock": {"1": [2, None]},
            "cartas": {"1": {"slug": "carta-1"}},
            "pedidos": [],
            "ahora_ms": 0,
            "index_html": "app.js?v=79",
            "juego_html": "app.js?v=79",
            "carta_js_v": 8,
            "ficha_html": "carta.js?v=8",
            "paginas": {"Inicio": 200, "Catálogo": 200, "Panel": 200, "Ficha": 200,
                        "Sitemap": 200, "Robots": 200, "404": 404},
            "repo": (404, None),
        }
        d.update(cambios)
        return d

    def test_todo_sano(self):
        s = S.resumen(S.correr(self.datos()))
        self.assertEqual((s["rojos"], s["amarillos"], s["verdes"]), (0, 0, 13))

    def test_rojos_primero(self):
        malo = {"reservas": {}, "err": "github list 401"}
        s = S.resumen(S.correr(self.datos(reservas=malo, repo=(200, {"private": False}))))
        self.assertEqual((s["rojos"], s["amarillos"]), (1, 1))
        self.assertEqual(s["detalle"][0]["nombre"], "Token de GitHub")
        self.assertEqual(s["detalle"][1]["nombre"], "Repo privado")


class TestMain(unittest.TestCase):
    def test_si_falla_borra_la_salida_vieja_y_sale_con_2(self):
        import os
        import tempfile
        from unittest import mock
        d = tempfile.mkdtemp()
        salida = os.path.join(d, "salud.json")
        with open(salida, "w", encoding="utf-8") as f:
            f.write('{"viejo": true}')
        with mock.patch.object(S, "recolectar", side_effect=AttributeError("CARTA_JS_V no encontrado")):
            codigo = S.main(["--salida", salida])
        self.assertEqual(codigo, 2)
        self.assertFalse(os.path.exists(salida))   # un resultado viejo nunca se lee como nuevo


if __name__ == "__main__":
    unittest.main()
