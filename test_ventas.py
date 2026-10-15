# -*- coding: utf-8 -*-
import datetime as dt
import unittest

import ventas as V


def venta(id_, name, qty, price, date, channel="Venta directa"):
    return {"id": id_, "name": name, "qty": qty, "price": price, "date": date, "channel": channel}


class TestMeses(unittest.TestCase):
    def test_mes_anterior_normal(self):
        self.assertEqual(V.mes_anterior("2026-10"), "2026-09")

    def test_enero_vuelve_a_diciembre(self):
        self.assertEqual(V.mes_anterior("2026-01"), "2025-12")


class TestTransacciones(unittest.TestCase):
    def test_un_pedido_web_es_una_venta(self):
        tx = V.transacciones([venta(1, "A", 2, 100, "2026-10-01", "Pedido web R-0040"),
                              venta(2, "B", 1, 500, "2026-10-01", "Pedido web R-0040")])
        self.assertEqual(len(tx), 1)
        self.assertEqual(tx[0]["monto"], 700)
        self.assertTrue(tx[0]["web"])

    def test_cada_venta_directa_es_una(self):
        tx = V.transacciones([venta(1, "A", 1, 100, "2026-10-01"),
                              venta(2, "B", 1, 100, "2026-10-01")])
        self.assertEqual(len(tx), 2)


class TestResumen(unittest.TestCase):
    HOY = dt.date(2026, 10, 14)
    VENTAS = [
        venta(1, "Ahri", 1, 40000, "2026-10-13", "Pedido web R-0040"),
        venta(2, "Lux", 2, 10000, "2026-10-13", "Pedido web R-0040"),
        venta(3, "Seal", 1, 23000, "2026-10-02"),
        venta(4, "Rengar", 1, 15000, "2026-09-20"),
    ]

    def test_ingresos_y_ventas_del_mes(self):
        r = V.resumen(self.VENTAS, self.HOY)
        self.assertEqual(r["ingresos_mes"], 83000)
        self.assertEqual(r["ventas_mes"], 2)          # R-0040 cuenta como UNA
        self.assertEqual(r["ticket_promedio"], 41500)

    def test_mes_anterior_y_7_dias(self):
        r = V.resumen(self.VENTAS, self.HOY)
        self.assertEqual(r["ingresos_mes_anterior"], 15000)
        self.assertEqual(r["ultimos_7_dias"], 60000)  # solo el pedido del 13

    def test_web_contra_directas(self):
        r = V.resumen(self.VENTAS, self.HOY)
        self.assertEqual(r["web"], {"monto": 60000, "ventas": 1})
        self.assertEqual(r["directas"], {"monto": 23000, "ventas": 1})

    def test_top_por_monto(self):
        r = V.resumen(self.VENTAS, self.HOY)
        self.assertEqual([c["carta"] for c in r["top_monto"]], ["Ahri", "Seal", "Lux"])

    def test_mes_sin_ventas(self):
        r = V.resumen([], self.HOY)
        self.assertEqual((r["ingresos_mes"], r["ventas_mes"], r["ticket_promedio"]), (0, 0, 0))


class TestPedidos(unittest.TestCase):
    H = 3600 * 1000
    PEDIDOS = [
        {"id": "R-0040", "estado": "confirmado", "ts": 0, "total": 60000, "items": []},
        {"id": "R-0041", "estado": "confirmado", "ts": 0, "total": 5000, "items": []},
        {"id": "R-0042", "estado": "pendiente", "ts": 0, "total": 900, "items": []},
    ]

    def test_sin_anotar_detecta_confirmados_que_faltan_en_la_caja(self):
        caja = [venta(1, "Ahri", 1, 40000, "2026-10-13", "Pedido web R-0040")]
        self.assertEqual(V.sin_anotar(caja, self.PEDIDOS), [{"id": "R-0041", "monto": 5000}])

    def test_estado_pedidos(self):
        e = V.estado_pedidos(self.PEDIDOS, ahora_ms=49 * self.H)
        self.assertEqual(e["pendientes"], 0)
        self.assertEqual(e["vencidos"], ["R-0042"])
        self.assertEqual(e["confirmados"], 2)

    def test_sin_caja_no_marca_todo_como_sin_anotar(self):
        r = V.armar([], self.PEDIDOS, dt.date(2026, 10, 14), 0, caja_leida=False)
        self.assertEqual(r["sin_anotar"], [])
        self.assertFalse(r["caja_leida"])


class TestAnotar(unittest.TestCase):
    def test_replica_el_check_del_panel(self):
        ped = {"id": "R-0040", "ts": 1791900000000, "items": [
            {"id": 5, "name": "Ahri", "qty": 1, "price": 40000, "foil": False},
            {"id": 6, "name": "Lux", "qty": 2, "price": 10000, "foil": True},
            {"id": 7, "name": "Booster", "qty": 1, "price": 9000, "preorden": True}]}
        lineas = V.lineas_para_anotar(ped)
        self.assertEqual(len(lineas), 2)                 # la pre-orden no va a la caja
        self.assertEqual(lineas[1]["name"], "Lux (Foil)")
        self.assertEqual(lineas[0]["channel"], "Pedido web R-0040")
        self.assertEqual(lineas[0]["date"], V.fecha_ms(1791900000000))


if __name__ == "__main__":
    unittest.main()
