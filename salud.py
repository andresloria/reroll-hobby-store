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
