# -*- coding: utf-8 -*-
"""
ventas.py — métricas de ventas de Reroll a partir del respaldo de la caja.

La sección Ventas del panel vive en el localStorage del navegador (clave
reroll_sales), con UNA ENTRADA POR CARTA: [{id,name,qty,price,date,channel}].
La skill /ventas la copia a reportes/ventas-AAAA-MM-DD.json y corre esto.

Uso:
    python ventas.py reportes/ventas-2026-10-14.json --json --salida reportes/_tmp/ventas.json
    python ventas.py --solo-pedidos --json --salida reportes/_tmp/ventas.json   # sin Chrome
    python ventas.py --anotar R-0036     # entradas para anotar en la caja
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
WEB = re.compile(r"^Pedido web (R-\d+)$")
H48_MS = 48 * 3600 * 1000


def mes_de(fecha):
    return (fecha or "")[:7]


def mes_anterior(mes):
    a, m = int(mes[:4]), int(mes[5:7])
    a, m = (a - 1, 12) if m == 1 else (a, m - 1)
    return "%04d-%02d" % (a, m)


def _monto(v):
    return int(v.get("price") or 0) * int(v.get("qty") or 1)


def transacciones(ventas):
    """Todas las entradas de un mismo «Pedido web R-XXXX» son UNA venta;
    cada entrada con otro canal (Venta directa, Preórden…) es una venta."""
    web, otras = {}, []
    for v in ventas:
        m = WEB.match(v.get("channel") or "")
        if m:
            t = web.setdefault(m.group(1), {"clave": m.group(1), "fecha": v.get("date") or "",
                                            "monto": 0, "web": True})
            t["monto"] += _monto(v)
        else:
            otras.append({"clave": "v%s" % v.get("id"), "fecha": v.get("date") or "",
                          "monto": _monto(v), "web": False})
    return list(web.values()) + otras


def resumen(ventas, hoy):
    mes = hoy.strftime("%Y-%m")
    ant = mes_anterior(mes)
    desde7, hasta = (hoy - dt.timedelta(days=6)).isoformat(), hoy.isoformat()
    tx = transacciones(ventas)
    del_mes = [t for t in tx if mes_de(t["fecha"]) == mes]
    ingresos = sum(t["monto"] for t in del_mes)
    n = len(del_mes)
    web = [t for t in del_mes if t["web"]]
    directas = [t for t in del_mes if not t["web"]]

    por_carta = {}
    for v in ventas:
        if mes_de(v.get("date")) != mes:
            continue
        nombre = v.get("name") or "?"
        c = por_carta.setdefault(nombre, {"carta": nombre, "monto": 0, "unidades": 0})
        c["monto"] += _monto(v)
        c["unidades"] += int(v.get("qty") or 1)
    cartas = list(por_carta.values())

    return {
        "mes": mes,
        "ingresos_mes": ingresos,
        "ventas_mes": n,
        "ticket_promedio": round(ingresos / n) if n else 0,
        "ingresos_mes_anterior": sum(t["monto"] for t in tx if mes_de(t["fecha"]) == ant),
        "ultimos_7_dias": sum(t["monto"] for t in tx if desde7 <= t["fecha"] <= hasta),
        "web": {"monto": sum(t["monto"] for t in web), "ventas": len(web)},
        "directas": {"monto": sum(t["monto"] for t in directas), "ventas": len(directas)},
        "top_monto": sorted(cartas, key=lambda c: -c["monto"])[:5],
        "top_unidades": sorted(cartas, key=lambda c: -c["unidades"])[:5],
    }


def estado_pedidos(pedidos, ahora_ms):
    pend = [p for p in pedidos if p.get("estado") == "pendiente"]
    venc = [p for p in pend if ahora_ms - int(p.get("ts", 0)) >= H48_MS]
    return {"pendientes": len(pend) - len(venc),
            "vencidos": [p["id"] for p in venc],
            "rechazados": sum(1 for p in pedidos if p.get("estado") == "rechazado"),
            "confirmados": sum(1 for p in pedidos if p.get("estado") == "confirmado")}


def sin_anotar(ventas, pedidos):
    """Pedidos confirmados sin ninguna entrada «Pedido web R-XXXX» en la caja.
    Pasó dos veces al confirmar por script (₡30.500 y ₡28.100)."""
    anotados = set()
    for v in ventas:
        m = WEB.match(v.get("channel") or "")
        if m:
            anotados.add(m.group(1))
    return [{"id": p["id"], "monto": int(p.get("total") or 0)}
            for p in pedidos if p.get("estado") == "confirmado" and p["id"] not in anotados]


def fecha_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d")


def lineas_para_anotar(pedido):
    """Lo mismo que registra el ✓ del panel: una entrada por línea, canal
    «Pedido web R-XXXX», fecha del pedido. Las pre-órdenes no van a la caja."""
    fecha = fecha_ms(int(pedido["ts"]))
    return [{"name": it["name"] + (" (Foil)" if it.get("foil") else ""),
             "qty": int(it["qty"]), "price": int(it["price"]),
             "date": fecha, "channel": "Pedido web " + pedido["id"]}
            for it in pedido.get("items", []) if not it.get("preorden")]


def armar(ventas, pedidos, hoy, ahora_ms, caja_leida):
    out = resumen(ventas, hoy)
    out["caja_leida"] = caja_leida
    out["pedidos"] = estado_pedidos(pedidos, ahora_ms)
    # sin caja no se puede saber qué falta anotar: vacío, no «todos»
    out["sin_anotar"] = sin_anotar(ventas, pedidos) if caja_leida else []
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Métricas de ventas de Reroll")
    ap.add_argument("caja", nargs="?", help="respaldo de la caja (reportes/ventas-AAAA-MM-DD.json)")
    ap.add_argument("--solo-pedidos", action="store_true", help="sin caja: solo data/pedidos.json")
    ap.add_argument("--anotar", metavar="R-XXXX", help="imprime las entradas a anotar de ese pedido")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--salida")
    a = ap.parse_args(argv)

    with open(os.path.join(ROOT, "data", "pedidos.json"), encoding="utf-8") as f:
        pedidos = json.load(f).get("pedidos", [])

    if a.anotar:
        ped = next((p for p in pedidos if p["id"] == a.anotar), None)
        if not ped:
            print("No existe el pedido %s en data/pedidos.json" % a.anotar)
            return 1
        print(json.dumps(lineas_para_anotar(ped), ensure_ascii=False, indent=2))
        return 0

    if not a.solo_pedidos and not a.caja:
        ap.error("falta el archivo de la caja, o usá --solo-pedidos")
    ventas = []
    if not a.solo_pedidos:
        with open(a.caja, encoding="utf-8") as f:
            ventas = json.load(f)

    out = armar(ventas, pedidos, dt.date.today(), int(time.time() * 1000),
                caja_leida=not a.solo_pedidos)
    if a.salida:
        os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
        with open(a.salida, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print("%s: ₡%s en %d venta(s)" % (out["mes"], "{:,}".format(out["ingresos_mes"]).replace(",", "."),
                                           out["ventas_mes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
