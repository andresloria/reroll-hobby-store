# -*- coding: utf-8 -*-
"""
salud.py — chequeos de salud de Reroll Hobby Store en producción.

Cada chequeo existe por un incidente real (ver
docs/superpowers/specs/2026-10-14-agentes-reroll-design.md). Lee el repo desde
origin/main con `git show` (no toca tus archivos) y producción por HTTP, con UNA
petición por recurso: una ráfaga de curl ya activó el bloqueo de Vercel.

Uso:
    git fetch origin            # antes: actualiza origin/main
    python salud.py             # tabla legible
    python salud.py --json --salida reportes/_tmp/salud.json
Código de salida 1 si hay algún rojo.
"""
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
ROJO, AMARILLO, VERDE = "rojo", "amarillo", "verde"
H48_MS = 48 * 3600 * 1000


def res(nombre, nivel, detalle=""):
    return {"nombre": nombre, "nivel": nivel, "detalle": detalle}


# ============================ chequeos críticos ============================

def chequear_token(reservas):
    """reservas = respuesta de api/reservas, o None si no respondió.
    Con "ts" la API leyó el repo; con "err" (o sin "ts") el token no sirve
    — así se cayó el 2026-08-06 y nadie se enteró en horas."""
    nombre = "Token de GitHub"
    if reservas is None:
        return res(nombre, ROJO, "api/reservas no respondió")
    if "ts" in reservas:
        return res(nombre, VERDE, "la API lee el repo")
    motivo = reservas.get("err") or "respuesta sin ts"
    return res(nombre, ROJO,
               "la API no puede leer el repo (%s): la tienda no registra pedidos" % motivo)


def chequear_deploy(prod, origen, minutos):
    """prod/origen = {"productos": [...], "stock": {...}}. Si difieren hace rato,
    el último push no llegó (como cuando maxDuration rompió el build)."""
    nombre = "Deploy en producción"
    if prod.get("productos") is None or prod.get("stock") is None:
        return res(nombre, ROJO, "no se pudo leer productos.json o data/stock.json de producción")
    distintos = [k for k in ("productos", "stock") if prod[k] != origen[k]]
    if not distintos:
        return res(nombre, VERDE, "producción coincide con origin/main")
    if minutos < 3:
        return res(nombre, AMARILLO, "deploy en curso: el último commit es de hace %d min" % int(minutos))
    return res(nombre, ROJO, "producción no coincide con origin/main en: %s" % ", ".join(distintos))


def chequear_stock_ilimitado(stock):
    """stock null = ilimitado y vendible. Pasó una vez con las 8.088 cartas."""
    nombre = "Stock ilimitado"
    malos = sorted(k for k, v in stock.items() if v[0] is None)
    if malos:
        return res(nombre, ROJO, "%d carta(s) con stock null (vendibles sin límite): %s"
                   % (len(malos), ", ".join(malos[:5])))
    return res(nombre, VERDE, "ninguna carta con stock null")


def chequear_stock_negativo(stock):
    nombre = "Stock negativo"

    def neg(v):
        return v is not None and v < 0

    malos = sorted(k for k, v in stock.items() if neg(v[0]) or (len(v) > 1 and neg(v[1])))
    if malos:
        return res(nombre, ROJO, "%d carta(s) con stock negativo: %s" % (len(malos), ", ".join(malos[:5])))
    return res(nombre, VERDE, "ningún stock negativo")


def chequear_foils_sin_stockf(productos, stock):
    """Toda carta con precio foil debe tener stockf (make_stock.py le pone 0).
    Si una entrada existente lo tiene null, algo escribió stock.json por fuera."""
    nombre = "Foils sin stock foil"
    malos = sorted(str(p["id"]) for p in productos
                   if p.get("foil") is not None
                   and str(p["id"]) in stock and stock[str(p["id"])][1] is None)
    if malos:
        return res(nombre, ROJO, "%d carta(s) con precio foil y stockf null: %s"
                   % (len(malos), ", ".join(malos[:5])))
    return res(nombre, VERDE, "toda carta con foil tiene stockf")


# ============================ avisos y rutina ============================

def chequear_pedidos_vencidos(pedidos, ahora_ms):
    """Pendientes de más de 48 h: ya liberaron su stock y esperan que Andrés
    los confirme o rechace. R-0033 estuvo 16 días así."""
    nombre = "Pedidos vencidos"
    venc = [p for p in pedidos
            if p.get("estado") == "pendiente" and ahora_ms - int(p.get("ts", 0)) >= H48_MS]
    if venc:
        partes = ["%s (%d días)" % (p["id"], (ahora_ms - int(p["ts"])) // 86400000) for p in venc]
        return res(nombre, AMARILLO, "%d sin resolver: %s" % (len(venc), ", ".join(partes)))
    return res(nombre, VERDE, "ninguno vencido")


def versiones(html):
    return sorted(set(re.findall(r"\?v=(\d+)", html)))


def chequear_cache_busting(index_html, juego_html, carta_js_v, ficha_html):
    """Regla 2 de CLAUDE.md: mismo ?v= en index y juego, y carta.js?v= = CARTA_JS_V.
    Una carta.js vieja no sabe leer data/stock.json y mostraría todo disponible."""
    nombre = "Cache-busting"
    vi, vj = versiones(index_html), versiones(juego_html)
    m = re.search(r"carta\.js\?v=(\d+)", ficha_html)
    vf = m.group(1) if m else None
    problemas = []
    if vi != vj:
        problemas.append("index usa ?v=%s y juego ?v=%s" % (",".join(vi), ",".join(vj)))
    elif len(vi) > 1:
        problemas.append("index y juego mezclan ?v=%s" % ",".join(vi))
    if vf != str(carta_js_v):
        problemas.append("las fichas cargan carta.js?v=%s pero CARTA_JS_V=%s" % (vf, carta_js_v))
    if problemas:
        return res(nombre, AMARILLO, "; ".join(problemas))
    return res(nombre, VERDE, "?v=%s en index y juego · carta.js?v=%s" % (",".join(vi), vf))


def chequear_cobertura(productos, cartas, stock):
    """Regla de oro: toda carta con ficha. Y toda carta con entrada de stock."""
    nombre = "Fichas y stock"
    ids = {str(p["id"]) for p in productos}
    sin_ficha = sorted(ids - set(cartas))
    sin_stock = sorted(ids - set(stock))
    huerfanas = sorted(set(stock) - ids)
    problemas = []
    if sin_ficha:
        problemas.append("%d sin ficha (%s)" % (len(sin_ficha), ", ".join(sin_ficha[:5])))
    if sin_stock:
        problemas.append("%d sin entrada de stock (%s)" % (len(sin_stock), ", ".join(sin_stock[:5])))
    if huerfanas:
        problemas.append("%d entradas de stock huérfanas (%s)" % (len(huerfanas), ", ".join(huerfanas[:5])))
    if problemas:
        return res(nombre, AMARILLO, "; ".join(problemas))
    return res(nombre, VERDE, "las %d cartas tienen ficha y stock" % len(ids))


def chequear_productos_sin_stock(productos):
    """El stock vive solo en data/stock.json; si reaparece en productos.json
    alguien publicó con una versión vieja del panel."""
    nombre = "productos.json sin stock"
    con = sorted(str(p["id"]) for p in productos if "stock" in p or "stockf" in p)
    if con:
        return res(nombre, AMARILLO,
                   "%d carta(s) traen stock dentro de productos.json (debe vivir solo en data/stock.json): %s"
                   % (len(con), ", ".join(con[:5])))
    return res(nombre, VERDE, "el stock vive solo en data/stock.json")


PAGINAS_CRITICAS = ("Inicio", "Catálogo")


def chequear_paginas(estados):
    """estados = {nombre: código HTTP}; 0 = sin respuesta. El 404 tiene que
    devolver 404 de verdad. Si se cae inicio o catálogo, la tienda no vende."""
    nombre = "Páginas"
    caidas = ["%s (HTTP %s)" % (k, v or "sin respuesta") for k, v in estados.items()
              if v != (404 if k == "404" else 200)]
    if not caidas:
        return res(nombre, VERDE, "responden las %d páginas" % len(estados))
    criticas = [k for k in PAGINAS_CRITICAS if estados.get(k) != 200]
    return res(nombre, ROJO if criticas else AMARILLO, "con problemas: " + ", ".join(caidas))


def chequear_precios(productos):
    nombre = "Precios"
    malos = sorted(str(p["id"]) for p in productos
                   if (p.get("price") or 0) <= 0
                   or (p.get("foil") is not None and p["foil"] <= 0))
    if malos:
        return res(nombre, AMARILLO, "%d carta(s) con precio <= 0: %s" % (len(malos), ", ".join(malos[:5])))
    return res(nombre, VERDE, "ningún precio en cero")


def chequear_ids(productos):
    nombre = "IDs únicos"
    vistos, dup = set(), set()
    for p in productos:
        (dup if p["id"] in vistos else vistos).add(p["id"])
    if dup:
        return res(nombre, AMARILLO, "IDs repetidos: %s" % ", ".join(str(i) for i in sorted(dup)[:5]))
    return res(nombre, VERDE, "sin IDs repetidos")


def chequear_repo_privado(status, cuerpo):
    """Consulta anónima a la API de GitHub: un repo privado responde 404."""
    nombre = "Repo privado"
    if status == 404:
        return res(nombre, VERDE, "el repo es privado")
    if status == 200 and isinstance(cuerpo, dict):
        if cuerpo.get("private"):
            return res(nombre, VERDE, "el repo es privado")
        return res(nombre, AMARILLO, "el repo sigue público")
    return res(nombre, AMARILLO, "no se pudo verificar (HTTP %s)" % (status or "sin respuesta"))


# ============================ composición ============================

ORDEN = {ROJO: 0, AMARILLO: 1, VERDE: 2}
EMOJI = {ROJO: "🔴", AMARILLO: "🟡", VERDE: "🟢"}


def correr(d):
    """d = datos ya leídos (ver recolectar). Devuelve los resultados, rojos primero."""
    r = [
        chequear_token(d["reservas"]),
        chequear_deploy(d["prod"], d["origen"], d["minutos_commit"]),
        chequear_stock_ilimitado(d["stock"]),
        chequear_stock_negativo(d["stock"]),
        chequear_foils_sin_stockf(d["productos"], d["stock"]),
        chequear_pedidos_vencidos(d["pedidos"], d["ahora_ms"]),
        chequear_cache_busting(d["index_html"], d["juego_html"], d["carta_js_v"], d["ficha_html"]),
        chequear_cobertura(d["productos"], d["cartas"], d["stock"]),
        chequear_productos_sin_stock(d["productos"]),
        chequear_paginas(d["paginas"]),
        chequear_precios(d["productos"]),
        chequear_ids(d["productos"]),
        chequear_repo_privado(*d["repo"]),
    ]
    return sorted(r, key=lambda x: ORDEN[x["nivel"]])   # sorted es estable


def resumen(resultados):
    def cuenta(n):
        return sum(1 for x in resultados if x["nivel"] == n)
    return {"rojos": cuenta(ROJO), "amarillos": cuenta(AMARILLO),
            "verdes": cuenta(VERDE), "detalle": resultados}


# ============================ lectura (red y git) ============================

SITIO = "https://rerollhobbystore.com"
REPO_API = "https://api.github.com/repos/andresloria/reroll-hobby-store"
REF = "origin/main"


def _get(url, como_json=True):
    """(status, cuerpo). status 0 = sin respuesta. Un reintento ante error de
    red, y siempre una pausa: nunca en ráfaga."""
    for intento in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "reroll-salud/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                crudo = r.read()
                cuerpo = json.loads(crudo) if como_json else crudo.decode("utf-8", "replace")
                return r.status, cuerpo
        except urllib.error.HTTPError as e:
            return e.code, None
        except Exception:
            if intento == 1:
                return 0, None
            time.sleep(3)
        finally:
            time.sleep(0.3)
    return 0, None


def _git_show(ruta):
    r = subprocess.run(["git", "show", "%s:%s" % (REF, ruta)], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git show %s:%s falló — ¿corriste git fetch?" % (REF, ruta))
    return r.stdout.decode("utf-8")


def recolectar():
    """Todo se lee de origin/main (no de tus archivos) y de producción."""
    def jg(ruta):
        return json.loads(_git_show(ruta))

    productos = jg("productos.json")
    stock = jg("data/stock.json")
    cartas = jg("cartas.json")
    pedidos = jg("data/pedidos.json").get("pedidos", [])
    carta_js_v = int(re.search(r"^CARTA_JS_V\s*=\s*(\d+)", _git_show("make_cartas.py"), re.M).group(1))
    slug = cartas[random.choice(list(cartas))]["slug"]
    ct = subprocess.run(["git", "log", "-1", "--format=%ct", REF], cwd=ROOT,
                        capture_output=True, text=True).stdout.strip()
    minutos = (time.time() - int(ct)) / 60 if ct else 999

    _, reservas = _get(SITIO + "/api/reservas")
    _, prod_productos = _get(SITIO + "/productos.json")
    _, prod_stock = _get(SITIO + "/data/stock.json")
    paginas = {}
    for nombre, ruta in (("Inicio", "/"), ("Catálogo", "/juego.html?g=Riftbound"),
                         ("Panel", "/admin.html"), ("Ficha", "/carta/%s.html" % slug),
                         ("Sitemap", "/sitemap.xml"), ("Robots", "/robots.txt"),
                         ("404", "/esta-pagina-no-existe-salud")):
        paginas[nombre], _ = _get(SITIO + ruta, como_json=False)
    repo = _get(REPO_API)

    return {
        "reservas": reservas,
        "prod": {"productos": prod_productos, "stock": prod_stock},
        "origen": {"productos": productos, "stock": stock},
        "minutos_commit": minutos,
        "productos": productos, "stock": stock, "cartas": cartas, "pedidos": pedidos,
        "ahora_ms": int(time.time() * 1000),
        "index_html": _git_show("index.html"), "juego_html": _git_show("juego.html"),
        "carta_js_v": carta_js_v, "ficha_html": _git_show("carta/%s.html" % slug),
        "paginas": paginas, "repo": repo,
    }


def main(argv):
    ruta = argv[argv.index("--salida") + 1] if "--salida" in argv else None
    # Un resultado viejo nunca debe leerse como si fuera de esta corrida: si
    # algo falla abajo, que no quede un salud.json de ayer diciendo «todo OK».
    if ruta and os.path.exists(ruta):
        os.remove(ruta)
    try:
        datos = recolectar()
    except Exception as e:
        print("No se pudo revisar la tienda: %s" % e)
        return 2
    s = resumen(correr(datos))
    if ruta:
        os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    if "--json" in argv:
        print(json.dumps(s, ensure_ascii=False, indent=2))
    else:
        print("Salud de la tienda: %d de %d en orden\n" % (s["verdes"], len(s["detalle"])))
        for x in s["detalle"]:
            print("%s %-26s %s" % (EMOJI[x["nivel"]], x["nombre"], x["detalle"]))
    return 1 if s["rojos"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
