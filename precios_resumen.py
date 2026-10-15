# -*- coding: utf-8 -*-
"""
precios_resumen.py — resume reporte_precios.csv para el agente de precios.

Correr DESPUÉS de `python check_precios.py` (que escribe el CSV). No aplica nada.
    python precios_resumen.py --vivo --json --salida reportes/_tmp/precios.json
--vivo verifica contra TCGplayer en vivo las cartas donde un error cuesta plata.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request

from check_precios import round_crc

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
UMBRAL_CAIDA = -60          # % de caída que se marca, en cartas con stock
UMBRAL_CARO = 100000        # ₡: toda carta así de cara que cambie se verifica en vivo
TOP_IMPACTO = 10
DIAS_PREVENTA = 7
TOLERANCIA_VIVO = 0.15      # TCGCSV es una foto diaria: 15 % de deriva es normal


def fmt(n):
    return "{:,}".format(int(n)).replace(",", ".")


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def leer_csv(ruta):
    filas = []
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            for k in ("precio_actual", "precio_tcgplayer", "diferencia", "pct"):
                r[k] = int(r[k])
            filas.append(r)
    return filas


def stock_de(fila, stock):
    e = stock.get(fila["id"]) or [0, None]
    return int((e[1] or 0) if fila["tipo"] == "Foil" else (e[0] or 0))


def es_preventa(fecha_pub, hoy):
    """Set que todavía no salió, o salió hace menos de 7 días: sus precios son de
    preventa (Vendetta: Ahri ₡275.000 → ₡51.000 al release)."""
    if not fecha_pub:
        return False
    return dt.date.fromisoformat(fecha_pub[:10]) > hoy - dt.timedelta(days=DIAS_PREVENTA)


def rarezas(filas, stock, fechas_sets, hoy):
    out = []
    for r in filas:
        s = stock_de(r, stock)
        if r["estado"] == "bajo" and s > 0 and r["pct"] <= UMBRAL_CAIDA:
            out.append({"tipo": "caida", "id": r["id"], "carta": r["carta"], "set": r["set"],
                        "detalle": "%s baja %d%% (₡%s → ₡%s) y tenés %d"
                        % (r["carta"], r["pct"], fmt(r["precio_actual"]), fmt(r["precio_tcgplayer"]), s)})
    piso = [r for r in filas if r["precio_actual"] == 100 and r["estado"] == "subio"]
    if piso:
        out.append({"tipo": "piso", "cantidad": len(piso),
                    "detalle": "%d carta(s) salen del piso de ₡100: es su primer precio de mercado, "
                               "no una subida real" % len(piso),
                    "ejemplos": [r["carta"] for r in sorted(piso, key=lambda r: -r["precio_tcgplayer"])[:5]]})
    por_set = {}
    for r in filas:
        if es_preventa(fechas_sets.get(r["set"]), hoy):
            por_set[r["set"]] = por_set.get(r["set"], 0) + 1
    for st, n in sorted(por_set.items()):
        f = dt.date.fromisoformat(fechas_sets[st][:10])
        verbo = "sale" if f > hoy else "salió"
        out.append({"tipo": "preventa", "set": st, "cantidad": n,
                    "detalle": "%s %s el %s: sus %d cambios son precios de preventa (conviene esperar)"
                    % (st, verbo, f.isoformat(), n)})
    return out


def candidatos_vivo(filas, stock):
    """Lo que se verifica en vivo: las 10 de mayor impacto en tu stock + toda
    carta que cambie y valga ≥ ₡100.000."""
    con = [r for r in filas if stock_de(r, stock) > 0]
    top = sorted(con, key=lambda r: -abs(r["diferencia"] * stock_de(r, stock)))[:TOP_IMPACTO]
    caras = [r for r in filas if max(r["precio_actual"], r["precio_tcgplayer"]) >= UMBRAL_CARO]
    vistos, out = set(), []
    for r in top + caras:
        k = (r["id"], r["tipo"])
        if k not in vistos:
            vistos.add(k)
            out.append(r)
    return out


def precio_mercado(filas, productos, stock):
    """Para las cartas con stock: el precio de TCGplayer según la revisión,
    o el actual si no cambió. Es lo que permite seguir una carta en el tiempo."""
    nuevo = {r["id"]: r["precio_tcgplayer"] for r in filas if r["tipo"] != "Foil"}
    out = {}
    for p in productos:
        k = str(p["id"])
        if int((stock.get(k) or [0])[0] or 0) > 0:
            out[k] = nuevo.get(k, p.get("price") or 0)
    return out


def fila_corta(r, stock):
    s = stock_de(r, stock)
    return {"id": r["id"], "carta": r["carta"], "juego": r["juego"], "tipo": r["tipo"],
            "set": r["set"], "actual": r["precio_actual"], "tcg": r["precio_tcgplayer"],
            "pct": r["pct"], "stock": s, "impacto": r["diferencia"] * s}


def resumir(filas, stock, productos, fechas_sets, hoy):
    con = [r for r in filas if stock_de(r, stock) > 0]
    sin = [r for r in filas if stock_de(r, stock) == 0]

    def impacto(r):
        return r["diferencia"] * stock_de(r, stock)

    juegos = sorted({r["juego"] for r in filas})
    return {
        "cambios": {"total": len(filas),
                    "por_juego": {j: sum(1 for r in filas if r["juego"] == j) for j in juegos},
                    "subieron": sum(1 for r in filas if r["estado"] == "subio"),
                    "bajaron": sum(1 for r in filas if r["estado"] == "bajo")},
        "con_stock": {
            "total": len(con),
            "neto": sum(impacto(r) for r in con),
            "suben": [fila_corta(r, stock) for r in
                      sorted((r for r in con if r["estado"] == "subio"), key=lambda r: -impacto(r))[:10]],
            "bajan": [fila_corta(r, stock) for r in
                      sorted((r for r in con if r["estado"] == "bajo"), key=impacto)[:10]],
        },
        "vitrina": [fila_corta(r, stock) for r in sorted(sin, key=lambda r: -abs(r["diferencia"]))[:5]],
        "rarezas": rarezas(filas, stock, fechas_sets, hoy),
        "verificar": [fila_corta(r, stock) for r in candidatos_vivo(filas, stock)],
        "precio_mercado": precio_mercado(filas, productos, stock),
    }


def extraer_market(pricepoints, foil):
    """pricepoints = respuesta de mpapi. Fila foil: impresión Foil. Fila normal:
    Normal si tiene precio; si no, Foil (Rare/Epic de Riftbound son foil-only,
    y mpapi igual devuelve una entrada Normal vacía)."""
    por = {p.get("printingType"): p for p in (pricepoints or [])}

    def valor(t):
        p = por.get(t) or {}
        v = p.get("marketPrice") or p.get("listedMedianPrice")
        return float(v) if v else None

    if foil:
        return valor("Foil")
    return valor("Normal") or valor("Foil")


def grupo_de_set(st, grupos):
    """Set de productos.json → grupo de TCGplayer. Quita el código («OP17: …»),
    prueba exacto y si no, el grupo más corto que lo contenga."""
    n = norm(re.sub(r"^[A-Z]+\d+:\s*", "", st or ""))
    if not n:
        return None
    for g in grupos:
        if norm(g.get("name")) == n:
            return g
    cont = sorted((g for g in grupos if n in norm(g.get("name"))), key=lambda g: len(g.get("name", "")))
    return cont[0] if cont else None


# ============================ red (no se prueba con unittest) ============================

CATS = {"One Piece": 68, "Riftbound": 89}
CACHE = os.path.join(ROOT, "catalogo", "_cache")


def _get(url):
    for i in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except Exception:
            if i == 1:
                return None
            time.sleep(2)
    return None


def _leer(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def fechas_de_sets(filas):
    """{set de productos.json: publishedOn de TCGplayer}. Sin match → sin fecha."""
    out = {}
    for juego, cat in CATS.items():
        sets = {r["set"] for r in filas if r["juego"] == juego}
        if not sets:
            continue
        grupos = (_get("https://tcgcsv.com/tcgplayer/%d/groups" % cat) or {}).get("results", [])
        for st in sets:
            g = grupo_de_set(st, grupos)
            if g and g.get("publishedOn"):
                out[st] = g["publishedOn"]
    return out


def pid_de(fila, por_id, grupos_rb, cache_dir):
    """productId de TCGplayer. One Piece lo trae en la URL de la imagen;
    Riftbound se busca por nombre en los productos que cacheó check_precios."""
    p = por_id.get(fila["id"]) or {}
    m = re.search(r"/product/(\d+)_", p.get("img", "") or "")
    if m:
        return int(m.group(1))
    if fila["juego"] != "Riftbound":
        return None
    g = grupo_de_set(fila["set"], grupos_rb)
    if not g:
        return None
    prods = (_leer(os.path.join(cache_dir, "riftbound_%s_p.json" % g["groupId"])) or {}).get("results", [])
    n = norm(fila["carta"])
    for x in prods:
        if x.get("extendedData") and "(" not in x.get("name", "") and norm(x["name"]) == n:
            return x["productId"]
    return None


def verificar_en_vivo(candidatos, productos, cache_dir=CACHE):
    por_id = {str(p["id"]): p for p in productos}
    grupos_rb = (_leer(os.path.join(cache_dir, "riftbound_groups.json")) or {}).get("results", [])
    out = []
    for c in candidatos:
        pid = pid_de(c, por_id, grupos_rb, cache_dir)
        if pid is None:
            out.append(dict(c, vivo=None, coincide=None, nota="sin cruce con TCGplayer"))
            continue
        usd = extraer_market(_get("https://mpapi.tcgplayer.com/v2/product/%d/pricepoints" % pid),
                             c["tipo"] == "Foil")
        time.sleep(0.25)
        if usd is None:
            out.append(dict(c, vivo=None, coincide=None, nota="TCGplayer no tiene precio en vivo"))
            continue
        crc = round_crc(usd)
        out.append(dict(c, vivo=crc, vivo_usd=usd,
                        coincide=abs(crc - c["tcg"]) <= TOLERANCIA_VIVO * max(c["tcg"], 1)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Resumen de reporte_precios.csv")
    ap.add_argument("--csv", default=os.path.join(ROOT, "reporte_precios.csv"))
    ap.add_argument("--vivo", action="store_true", help="verificar contra TCGplayer en vivo")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--salida")
    a = ap.parse_args(argv)
    # un resumen viejo nunca debe leerse como si fuera de esta corrida
    if a.salida and os.path.exists(a.salida):
        os.remove(a.salida)
    try:
        filas = leer_csv(a.csv)
    except (OSError, ValueError) as e:
        print("No se pudo leer %s (¿corrió check_precios.py?): %s" % (a.csv, e))
        return 2
    stock = _leer(os.path.join(ROOT, "data", "stock.json")) or {}
    productos = _leer(os.path.join(ROOT, "productos.json")) or []
    out = resumir(filas, stock, productos, fechas_de_sets(filas), dt.date.today())
    if a.vivo:
        out["verificar"] = verificar_en_vivo(out["verificar"], productos)
    # si el CSV es viejo, el agente no corrió check_precios: hay que avisarlo
    out["csv_minutos"] = int((time.time() - os.path.getmtime(a.csv)) / 60)

    if a.salida:
        os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
        with open(a.salida, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        cs = out["con_stock"]
        print("%d cambios · %d en cartas con stock · neto ₡%s" % (out["cambios"]["total"], cs["total"], fmt(cs["neto"])))
        for r in out["rarezas"]:
            print("  · " + r["detalle"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
