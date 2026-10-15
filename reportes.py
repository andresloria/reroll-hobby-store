# -*- coding: utf-8 -*-
"""
reportes.py — arma el reporte de /reporte, lo compara con el anterior y lo
guarda en reportes/ (en .gitignore: tiene montos de la caja).

    python reportes.py --salud reportes/_tmp/salud.json --precios reportes/_tmp/precios.json \
                       --ventas reportes/_tmp/ventas.json
Si un agente falló, se omite su archivo y el reporte lo marca como faltante.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

from ventas import mes_anterior

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(ROOT, "reportes")
PATRON = re.compile(r"^\d{4}-\d{2}-\d{2}(_\d{4})?\.json$")
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "setiembre", "octubre", "noviembre", "diciembre"]
VENCIDOS_SALUD = "Pedidos vencidos"   # nombre del chequeo de salud.py; ventas ya lo cuenta


def fmt(n, signo=False):
    s = "{:,}".format(abs(int(n))).replace(",", ".")
    if signo:
        return ("+" if n >= 0 else "-") + "₡" + s
    return ("-" if n < 0 else "") + "₡" + s


def fecha_larga(f):
    d = dt.date.fromisoformat(f[:10])
    return "%d de %s de %d" % (d.day, MESES[d.month - 1], d.year)


def nombre_mes(mes):
    return MESES[int(mes[5:7]) - 1]


def inventario(productos, stock):
    """Mismo cálculo que el panel (invTotalValue): precio normal × stock normal."""
    valor = unidades = foil = 0
    for p in productos:
        e = stock.get(str(p["id"])) or [0, None]
        s = int(e[0] or 0)
        valor += int(p.get("price") or 0) * s
        unidades += s
        foil += int(e[1] or 0) if len(e) > 1 else 0
    return {"valor": valor, "unidades": unidades, "unidades_foil": foil}


def nombre_base(directorio, fecha, hhmm):
    """«2026-10-14», o «2026-10-14_1530» si ya hubo un reporte ese día."""
    if os.path.exists(os.path.join(directorio, fecha + ".json")):
        return "%s_%s" % (fecha, hhmm)
    return fecha


def reporte_anterior(directorio, base_actual):
    """El más reciente ANTES del actual. Salta respaldos de la caja y JSON rotos."""
    if not os.path.isdir(directorio):
        return None
    tope = base_actual + ".json"
    nombres = sorted(n for n in os.listdir(directorio) if PATRON.match(n) and n < tope)
    for n in reversed(nombres):
        try:
            with open(os.path.join(directorio, n), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            continue
    return None


def armar(fecha, salud, precios, ventas, inv):
    rep = {"fecha": fecha, "inventario": inv,
           "faltan": [n for n, v in (("salud", salud), ("precios", precios), ("ventas", ventas)) if v is None]}
    if salud is not None:
        rep["salud"] = salud
    if ventas is not None:
        rep["ventas"] = {k: ventas.get(k) for k in ("mes", "ingresos_mes", "ventas_mes", "ticket_promedio",
                                                     "ingresos_mes_anterior", "ultimos_7_dias", "caja_leida",
                                                     "web", "directas", "top_monto")}
        ped = ventas.get("pedidos") or {}
        rep["pedidos"] = {"pendientes": ped.get("pendientes", 0),
                          "vencidos": len(ped.get("vencidos", [])),
                          "vencidos_ids": ped.get("vencidos", []),
                          "sin_anotar": ventas.get("sin_anotar", [])}
    rep["precio_mercado"] = {}
    if precios is not None:
        cs = precios.get("con_stock") or {}
        rep["precios"] = {"cambios_total": (precios.get("cambios") or {}).get("total", 0),
                          "cambios_con_stock": cs.get("total", 0),
                          "neto_inventario": cs.get("neto", 0),
                          "aplicados": False,
                          "rarezas": precios.get("rarezas", []),
                          "no_coinciden": [v for v in precios.get("verificar", [])
                                           if v.get("coincide") is False]}
        rep["precio_mercado"] = precios.get("precio_mercado", {})
    return rep


def atencion(rep):
    """Orden del spec: rojos de salud → (lo que faltó) → ventas sin anotar →
    pedidos esperando → precios pendientes → amarillos de salud."""
    salud = (rep.get("salud") or {}).get("detalle", [])
    a = ["🔴 %s: %s" % (x["nombre"], x["detalle"]) for x in salud if x["nivel"] == "rojo"]
    a += ["⚠️ No se pudo correr %s: esa parte del reporte falta" % n for n in rep.get("faltan", [])]
    ped = rep.get("pedidos") or {}
    a += ["🟡 %s está confirmado pero falta en tu caja: %s por anotar" % (s["id"], fmt(s["monto"]))
          for s in ped.get("sin_anotar", [])]
    if ped.get("pendientes"):
        a.append("🟡 %d pedido(s) esperando que los confirmés" % ped["pendientes"])
    if ped.get("vencidos"):
        a.append("🟡 %d pedido(s) vencido(s) sin resolver: %s"
                 % (ped["vencidos"], ", ".join(ped.get("vencidos_ids", []))))
    pr = rep.get("precios") or {}
    if pr.get("cambios_con_stock") and not pr.get("aplicados"):
        a.append("🟡 Precios: %s en tu inventario (%d cambios en cartas que tenés), esperando tu «actualiza»"
                 % (fmt(pr["neto_inventario"], signo=True), pr["cambios_con_stock"]))
    a += ["🟡 %s: %s" % (x["nombre"], x["detalle"]) for x in salud
          if x["nivel"] == "amarillo" and not (x["nombre"] == VENCIDOS_SALUD and "pedidos" in rep)]
    return a or ["✅ Todo en orden"]


def comparar(actual, anterior):
    if not anterior:
        return None
    c = {"desde": anterior.get("fecha", "?")}
    ia = (anterior.get("inventario") or {}).get("valor")
    if ia is not None:
        c["inventario"] = (ia, actual["inventario"]["valor"])
    va, vb = anterior.get("ventas") or {}, actual.get("ventas") or {}
    if va.get("mes") and va.get("mes") == vb.get("mes"):
        c["ingresos_mes"] = (va.get("ingresos_mes", 0), vb.get("ingresos_mes", 0))
    pa, pb = anterior.get("precio_mercado") or {}, actual.get("precio_mercado") or {}
    cambios = [(k, pa[k], pb[k]) for k in pb if k in pa and pa[k] != pb[k]]
    c["precios"] = sorted(cambios, key=lambda t: -abs(t[2] - t[1]))[:5]
    return c


def render_md(rep, comp, nombres):
    L = ["# Reporte Reroll — %s" % fecha_larga(rep["fecha"]), "", "## Lo que necesita tu atención", ""]
    L += ["- " + x for x in atencion(rep)]

    L += ["", "## Salud del sitio", ""]
    s = rep.get("salud")
    if s:
        total = s["rojos"] + s["amarillos"] + s["verdes"]
        icono = "🔴" if s["rojos"] else ("🟡" if s["amarillos"] else "🟢")
        L.append("%s %d de %d en orden" % (icono, s["verdes"], total))
        L += ["- %s %s: %s" % ("🔴" if x["nivel"] == "rojo" else "🟡", x["nombre"], x["detalle"])
              for x in s["detalle"] if x["nivel"] != "verde"]
    else:
        L.append("No se pudo revisar.")

    L += ["", "## Ventas e ingresos", ""]
    v = rep.get("ventas")
    if v:
        if not v.get("caja_leida"):
            L.append("⚠️ No se pudo leer la caja de tu Chrome: estos números salen solo de los pedidos web.")
        L.append("%s en %s · %d venta(s) · ticket promedio %s"
                 % (fmt(v["ingresos_mes"]), nombre_mes(v["mes"]), v["ventas_mes"], fmt(v["ticket_promedio"])))
        ant = v.get("ingresos_mes_anterior") or 0
        if ant:
            L.append("%+d%% contra %s (%s)" % (round((v["ingresos_mes"] - ant) * 100 / ant),
                                              nombre_mes(mes_anterior(v["mes"])), fmt(ant)))
        L.append("Últimos 7 días: %s" % fmt(v["ultimos_7_dias"]))
        w, d = v.get("web") or {}, v.get("directas") or {}
        L.append("Web: %s en %d venta(s) · Directas: %s en %d venta(s)"
                 % (fmt(w.get("monto", 0)), w.get("ventas", 0), fmt(d.get("monto", 0)), d.get("ventas", 0)))
        if v.get("top_monto"):
            L.append("Lo que más vendiste: " + ", ".join(
                "%s (%s)" % (c["carta"], fmt(c["monto"])) for c in v["top_monto"][:3]))
    else:
        L.append("No se pudo revisar.")

    L += ["", "## Precios", ""]
    pr = rep.get("precios")
    if pr:
        L.append("%d cambios en total · %d en cartas que tenés · %s en tu inventario · sin aplicar"
                 % (pr["cambios_total"], pr["cambios_con_stock"], fmt(pr["neto_inventario"], signo=True)))
        L += ["- " + r["detalle"] for r in pr.get("rarezas", [])]
        L += ["- ⚠️ %s: el reporte dice %s pero TCGplayer en vivo dice %s"
              % (n["carta"], fmt(n["tcg"]), fmt(n["vivo"])) for n in pr.get("no_coinciden", [])]
    else:
        L.append("No se pudo revisar.")

    if comp:
        L += ["", "## Contra el reporte anterior (%s)" % fecha_larga(comp["desde"]), ""]
        if "inventario" in comp:
            L.append("- Inventario %s → %s" % (fmt(comp["inventario"][0]), fmt(comp["inventario"][1])))
        if "ingresos_mes" in comp:
            L.append("- Ingresos del mes %s → %s" % (fmt(comp["ingresos_mes"][0]), fmt(comp["ingresos_mes"][1])))
        L += ["- %s %s → %s" % (nombres.get(k, "#" + k), fmt(a), fmt(b)) for k, a, b in comp.get("precios", [])]
    else:
        L += ["", "## Contra el reporte anterior", "",
              "Este es el primer reporte: la próxima vez vas a ver la comparación acá."]
    return "\n".join(L) + "\n"


def _leer(ruta):
    if not ruta or not os.path.exists(ruta):
        return None
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except ValueError:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Arma el reporte de Reroll")
    ap.add_argument("--salud")
    ap.add_argument("--precios")
    ap.add_argument("--ventas")
    ap.add_argument("--dir", default=DIR)
    a = ap.parse_args(argv)

    with open(os.path.join(ROOT, "productos.json"), encoding="utf-8") as f:
        productos = json.load(f)
    with open(os.path.join(ROOT, "data", "stock.json"), encoding="utf-8") as f:
        stock = json.load(f)

    ahora = dt.datetime.now()
    fecha = ahora.strftime("%Y-%m-%d")
    base = nombre_base(a.dir, fecha, ahora.strftime("%H%M"))
    rep = armar(fecha, _leer(a.salud), _leer(a.precios), _leer(a.ventas), inventario(productos, stock))
    comp = comparar(rep, reporte_anterior(a.dir, base))
    md = render_md(rep, comp, {str(p["id"]): p["name"] for p in productos})

    os.makedirs(a.dir, exist_ok=True)
    with open(os.path.join(a.dir, base + ".json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    with open(os.path.join(a.dir, base + ".md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    print("Guardado en reportes/%s.md" % base)
    return 0


if __name__ == "__main__":
    sys.exit(main())
