# Agentes de Reroll — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cuatro comandos (`/precios`, `/salud`, `/ventas`, `/reporte`) que Andrés llama a mano para revisar precios, la salud de la tienda, sus ventas, y un reporte que junta todo.

**Architecture:** Lo mecánico va en scripts de Python con pruebas (`salud.py`, `ventas.py`, `precios_resumen.py`, `reportes.py`); el criterio y la explicación los ponen dos subagentes (`agente-precios`, `agente-salud`) y cuatro skills que los orquestan. Los datos pasan entre piezas por archivos JSON en `reportes/_tmp/`, no copiados a mano por el modelo. Ventas se lee del `localStorage` del Chrome de Andrés con la extensión Claude in Chrome.

**Tech Stack:** Python 3.12 (solo biblioteca estándar; pruebas con `unittest`), skills y subagentes de Claude Code (Markdown con frontmatter YAML), Claude in Chrome.

**Spec:** `docs/superpowers/specs/2026-10-14-agentes-reroll-design.md`

## Global Constraints

- **Solo biblioteca estándar de Python.** No hay pytest ni pip: el proyecto no tiene build ni dependencias (CLAUDE.md, Stack).
- **Pruebas:** `python -m unittest test_<modulo> -v`, desde la raíz del repo.
- **Commits** terminan con: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`
- **Sin push durante la implementación.** Todo queda en commits locales; el push requiere OK explícito de Andrés (CLAUDE.md, regla 4).
- **`reportes/` va en `.gitignore`.** Tiene montos de la caja; el repo es público.
- **Una petición por recurso a producción**, en secuencia, nunca en ráfaga (una ráfaga de ~30 `curl` activó el Vercel Security Checkpoint).
- **Ningún agente aplica precios ni publica.** `check_precios.py --aplicar`, `git commit` y `git push` solo ocurren en el flujo «Aplicar» de `/precios`, tras el «actualiza» de Andrés.
- **Salud y ventas no modifican** el código, `productos.json`, `data/stock.json`, `data/pedidos.json` ni la caja del navegador. Solo escriben en `reportes/`.
- **Los agentes no corren git.** La skill que los lanza actualiza el repo antes (evita dos procesos de git compitiendo por el lock).
- **Texto para Andrés en español con voseo tico.** Montos con punto de miles: `₡1.935.500`.
- **JSON** con `ensure_ascii=False`; archivos en UTF-8.

## Review Focus

- **Primer reporte de la historia:** no hay reporte anterior → la sección de comparación dice que es el primero, no revienta. *(Task 7: `test_primer_reporte`)*
- **Enero:** el mes anterior es diciembre del año anterior, no el mes «0». *(Task 4: `test_enero_vuelve_a_diciembre`)*
- **Chrome desconectado:** con `--solo-pedidos` no hay caja, y `sin_anotar` debe quedar vacío en vez de marcar TODOS los pedidos confirmados como faltantes. *(Task 4: `test_sin_caja_no_marca_todo_como_sin_anotar`)*
- **Dos reportes el mismo día:** el segundo no pisa al primero, y «el anterior» del segundo es el primero. *(Task 7: `test_segundo_reporte_del_dia_no_pisa`, `test_mismo_dia_el_anterior_es_el_primero`)*
- **Inicio o catálogo caídos:** es rojo (la tienda no vende), no amarillo como una página secundaria. *(Task 2: `test_inicio_caido_es_rojo`)*

---

## Mapa de archivos

| Archivo | Responsabilidad |
|---|---|
| `salud.py` | chequeos puros + lectura (git show / HTTP) + CLI |
| `test_salud.py` | pruebas de los chequeos y de `correr` |
| `ventas.py` | métricas de la caja, pedidos, ventas sin anotar, líneas para anotar |
| `test_ventas.py` | pruebas |
| `precios_resumen.py` | resumen de `reporte_precios.csv`: rarezas, candidatos, verificación en vivo |
| `test_precios_resumen.py` | pruebas |
| `reportes.py` | armar el reporte, compararlo con el anterior, guardarlo, renderizar el Markdown |
| `test_reportes.py` | pruebas |
| `.claude/agents/agente-salud.md` | subagente: corre `salud.py` y explica |
| `.claude/agents/agente-precios.md` | subagente: corre `check_precios.py` + `precios_resumen.py --vivo` y explica |
| `.claude/skills/salud/SKILL.md` | `/salud` |
| `.claude/skills/precios/SKILL.md` | `/precios` (revisar + flujo «Aplicar») |
| `.claude/skills/ventas/SKILL.md` | `/ventas` |
| `.claude/skills/reporte/SKILL.md` | `/reporte` (coordinador) |
| `.gitignore` | agregar `reportes/` |
| `CLAUDE.md`, `SESSIONS.md` | documentación |

### Contratos JSON entre piezas

`reportes/_tmp/salud.json` (lo escribe `salud.py`):
```json
{"rojos": 0, "amarillos": 1, "verdes": 12,
 "detalle": [{"nombre": "Repo privado", "nivel": "amarillo", "detalle": "el repo sigue público"}]}
```

`reportes/_tmp/ventas.json` (lo escribe `ventas.py`):
```json
{"mes": "2026-10", "ingresos_mes": 83000, "ventas_mes": 2, "ticket_promedio": 41500,
 "ingresos_mes_anterior": 15000, "ultimos_7_dias": 60000,
 "web": {"monto": 60000, "ventas": 1}, "directas": {"monto": 23000, "ventas": 1},
 "top_monto": [{"carta": "Ahri", "monto": 40000, "unidades": 1}],
 "top_unidades": [{"carta": "Ahri", "monto": 40000, "unidades": 1}],
 "caja_leida": true,
 "pedidos": {"pendientes": 0, "vencidos": [], "rechazados": 0, "confirmados": 2},
 "sin_anotar": [{"id": "R-0041", "monto": 5000}]}
```

`reportes/_tmp/precios.json` (lo escribe `precios_resumen.py`). Cada carta va como *fila corta*:
`{"id","carta","juego","tipo","set","actual","tcg","pct","stock","impacto"}` (+ `vivo`, `vivo_usd`, `coincide`, `nota` en `verificar` cuando se usa `--vivo`).
```json
{"cambios": {"total": 300, "por_juego": {"One Piece": 250, "Riftbound": 50}, "subieron": 100, "bajaron": 200},
 "con_stock": {"total": 20, "neto": -114300, "suben": [], "bajan": []},
 "vitrina": [], "rarezas": [{"tipo": "caida", "detalle": "…"}], "verificar": [],
 "precio_mercado": {"803": 15000}, "csv_minutos": 4}
```

---

### Task 1: `salud.py` — chequeos críticos

**Files:**
- Create: `salud.py`
- Create: `test_salud.py`

**Interfaces:**
- Produces: constantes `ROJO`, `AMARILLO`, `VERDE`, `H48_MS`; `res(nombre, nivel, detalle="") -> dict`; `chequear_token(reservas: dict|None) -> dict`; `chequear_deploy(prod: dict, origen: dict, minutos: float) -> dict`; `chequear_stock_ilimitado(stock: dict) -> dict`; `chequear_stock_negativo(stock: dict) -> dict`; `chequear_foils_sin_stockf(productos: list, stock: dict) -> dict`. Cada resultado es `{"nombre": str, "nivel": "rojo"|"amarillo"|"verde", "detalle": str}`. `stock` es el formato de `data/stock.json`: `{"<id>": [stock, stockf]}`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Crear `test_salud.py`:

```python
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
```

- [ ] **Step 2: Correr y ver que fallan**

Run: `python -m unittest test_salud -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'salud'`

- [ ] **Step 3: Implementar lo mínimo**

Crear `salud.py`:

```python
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
```

- [ ] **Step 4: Correr y ver que pasan**

Run: `python -m unittest test_salud -v`
Expected: `Ran 15 tests ... OK`

- [ ] **Step 5: Commit**

```bash
git add salud.py test_salud.py
git commit -m "salud.py: chequeos criticos (token, deploy, stock, foils)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: `salud.py` — avisos y rutina

**Files:**
- Modify: `salud.py` (agregar debajo de los chequeos críticos)
- Modify: `test_salud.py` (agregar clases antes del `if __name__`)

**Interfaces:**
- Consumes: `res`, `ROJO`, `AMARILLO`, `VERDE`, `H48_MS` (Task 1).
- Produces: `chequear_pedidos_vencidos(pedidos: list, ahora_ms: int) -> dict`; `versiones(html: str) -> list[str]`; `chequear_cache_busting(index_html: str, juego_html: str, carta_js_v: int, ficha_html: str) -> dict`; `chequear_cobertura(productos: list, cartas: dict, stock: dict) -> dict`; `chequear_productos_sin_stock(productos: list) -> dict`; `chequear_paginas(estados: dict[str, int]) -> dict` (claves `Inicio`, `Catálogo`, `Panel`, `Ficha`, `Sitemap`, `Robots`, `404`; valor = código HTTP, `0` = sin respuesta); `chequear_precios(productos) -> dict`; `chequear_ids(productos) -> dict`; `chequear_repo_privado(status: int, cuerpo: dict|None) -> dict`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Agregar a `test_salud.py`, antes del `if __name__ == "__main__":`:

```python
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
```

- [ ] **Step 2: Correr y ver que fallan**

Run: `python -m unittest test_salud -v`
Expected: FAIL — `AttributeError: module 'salud' has no attribute 'chequear_pedidos_vencidos'`

- [ ] **Step 3: Implementar**

Agregar a `salud.py`, debajo de `chequear_foils_sin_stockf`:

```python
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
```

- [ ] **Step 4: Correr y ver que pasan**

Run: `python -m unittest test_salud -v`
Expected: `Ran 38 tests ... OK`

- [ ] **Step 5: Commit**

```bash
git add salud.py test_salud.py
git commit -m "salud.py: avisos y chequeos de rutina

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `salud.py` — lectura, composición y CLI

**Files:**
- Modify: `salud.py` (agregar al final)
- Modify: `test_salud.py`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: todos los `chequear_*` (Tasks 1–2).
- Produces: `correr(d: dict) -> list[dict]` (resultados con rojos primero, luego amarillos, luego verdes; 13 resultados); `resumen(resultados) -> {"rojos","amarillos","verdes","detalle"}`; `recolectar() -> dict` (claves exactamente las de `datos()` en la prueba de abajo); `main(argv) -> int`. CLI: `python salud.py [--json] [--salida RUTA]`, sale con `1` si hay rojos y `2` si no pudo leer el repo.

- [ ] **Step 1: Escribir las pruebas que fallan**

Agregar a `test_salud.py`, antes del `if __name__`:

```python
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
```

- [ ] **Step 2: Correr y ver que fallan**

Run: `python -m unittest test_salud -v`
Expected: FAIL — `AttributeError: module 'salud' has no attribute 'resumen'`

- [ ] **Step 3: Implementar**

Agregar al final de `salud.py`:

```python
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
    try:
        datos = recolectar()
    except RuntimeError as e:
        print("No se pudo leer el repo: %s" % e)
        return 2
    s = resumen(correr(datos))
    if "--salida" in argv:
        ruta = argv[argv.index("--salida") + 1]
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
```

- [ ] **Step 4: Correr las pruebas**

Run: `python -m unittest test_salud -v`
Expected: `Ran 40 tests ... OK`

- [ ] **Step 5: Ignorar `reportes/`**

Agregar al final de `.gitignore`:

```
# historial de /reporte y respaldos de la caja: tienen montos, nunca al repo
reportes/
```

Verificar: `git check-ignore reportes/_tmp/salud.json` → imprime la ruta.

- [ ] **Step 6: Corrida real contra producción**

Run: `git fetch origin && python salud.py --salida reportes/_tmp/salud.json`
Expected: tabla con 13 renglones. **0 rojos.** Con el repo todavía público, 1 amarillo «Repo privado: el repo sigue público». El token en 🟢. Si sale otro rojo o amarillo, investigar antes de seguir: es o un bug del script o un problema real de la tienda, y hay que saber cuál.

Verificar además: `git status --short` no muestra `reportes/` (está ignorado).

- [ ] **Step 7: Commit**

```bash
git add salud.py test_salud.py .gitignore
git commit -m "salud.py: lectura de produccion y origin/main, CLI; reportes/ ignorado

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: `ventas.py`

**Files:**
- Create: `ventas.py`
- Create: `test_ventas.py`

**Interfaces:**
- Consumes: el respaldo de la caja = lista de `{"id","name","qty","price","date":"AAAA-MM-DD","channel"}` (formato de `localStorage.reroll_sales` del panel); `data/pedidos.json` = `{"seq", "pedidos": [{"id","ts","estado","total","items":[{"id","name","qty","price","foil","preorden"}]}]}`.
- Produces: `mes_anterior(mes: "AAAA-MM") -> "AAAA-MM"` (lo usa `reportes.py`); `transacciones(ventas) -> list[{"clave","fecha","monto","web"}]`; `resumen(ventas, hoy: date) -> dict`; `estado_pedidos(pedidos, ahora_ms) -> dict`; `sin_anotar(ventas, pedidos) -> list[{"id","monto"}]`; `fecha_ms(ms) -> "AAAA-MM-DD"`; `lineas_para_anotar(pedido) -> list[dict]`; `armar(ventas, pedidos, hoy, ahora_ms, caja_leida) -> dict` (forma de `ventas.json`). CLI: `python ventas.py CAJA.json | --solo-pedidos [--json] [--salida RUTA]` y `python ventas.py --anotar R-XXXX`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Crear `test_ventas.py`:

```python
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
```

- [ ] **Step 2: Correr y ver que fallan**

Run: `python -m unittest test_ventas -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'ventas'`

- [ ] **Step 3: Implementar**

Crear `ventas.py`:

```python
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
```

- [ ] **Step 4: Correr y ver que pasan**

Run: `python -m unittest test_ventas -v`
Expected: `Ran 13 tests ... OK`

- [ ] **Step 5: Corrida real sin caja**

Run: `python ventas.py --solo-pedidos --json`
Expected: JSON con `"caja_leida": false`, `"sin_anotar": []` y el estado real de los pedidos.

- [ ] **Step 6: Commit**

```bash
git add ventas.py test_ventas.py
git commit -m "ventas.py: metricas de la caja, pedidos y ventas sin anotar

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: `precios_resumen.py` — lógica

**Files:**
- Create: `precios_resumen.py`
- Create: `test_precios_resumen.py`

**Interfaces:**
- Consumes: `reporte_precios.csv` (de `check_precios.py`, con BOM; columnas `id,carta,juego,tipo,set,precio_actual,precio_tcgplayer,diferencia,pct,salto_fuerte,estado`; `tipo` es `Normal`/`Foil`; `estado` es `subio`/`bajo`); `data/stock.json`; `productos.json`; `round_crc` de `check_precios.py`.
- Produces: `fmt(n) -> str`; `norm(s) -> str`; `leer_csv(ruta) -> list[dict]` (números como int, `id` como str); `stock_de(fila, stock) -> int`; `es_preventa(fecha_pub: str|None, hoy: date) -> bool`; `rarezas(filas, stock, fechas_sets: dict[set, publishedOn], hoy) -> list[dict]`; `candidatos_vivo(filas, stock) -> list[fila]`; `precio_mercado(filas, productos, stock) -> dict[str, int]`; `fila_corta(r, stock) -> dict`; `resumir(filas, stock, productos, fechas_sets, hoy) -> dict` (forma de `precios.json` sin `csv_minutos`); `extraer_market(pricepoints, foil: bool) -> float|None`; `grupo_de_set(st, grupos) -> dict|None`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Crear `test_precios_resumen.py`:

```python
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


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Correr y ver que fallan**

Run: `python -m unittest test_precios_resumen -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'precios_resumen'`

- [ ] **Step 3: Implementar**

Crear `precios_resumen.py`:

```python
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
```

- [ ] **Step 4: Correr y ver que pasan**

Run: `python -m unittest test_precios_resumen -v`
Expected: `Ran 20 tests ... OK`

- [ ] **Step 5: Commit**

```bash
git add precios_resumen.py test_precios_resumen.py
git commit -m "precios_resumen.py: rarezas, candidatos a verificar y precio de mercado

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: `precios_resumen.py` — verificación en vivo y CLI

**Files:**
- Modify: `precios_resumen.py` (agregar al final)

**Interfaces:**
- Consumes: lo de Task 5; cachés que deja `check_precios.py` en `catalogo/_cache/` (`riftbound_groups.json` y `riftbound_<groupId>_p.json`, ambos con la forma `{"results": [...]}`).
- Produces: `fechas_de_sets(filas) -> dict[set, publishedOn]`; `pid_de(fila, por_id, grupos_rb, cache_dir) -> int|None`; `verificar_en_vivo(candidatos, productos, cache_dir) -> list[dict]` (agrega `vivo`, `vivo_usd`, `coincide`, o `nota`); `main(argv) -> int`. CLI: `python precios_resumen.py [--csv RUTA] [--vivo] [--json] [--salida RUTA]`.

- [ ] **Step 1: Implementar la parte de red**

Agregar al final de `precios_resumen.py`:

```python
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

    filas = leer_csv(a.csv)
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
```

- [ ] **Step 2: Las pruebas siguen pasando**

Run: `python -m unittest test_precios_resumen -v`
Expected: `Ran 20 tests ... OK`

- [ ] **Step 3: Corrida real**

Run (tarda ~6 min; usar timeout de 600000 ms): `python check_precios.py`
Run: `python precios_resumen.py --vivo --salida reportes/_tmp/precios.json`
Expected: una línea «N cambios · M en cartas con stock · neto ₡X» y las rarezas.

Verificar el JSON:
```bash
python -c "import json;d=json.load(open('reportes/_tmp/precios.json',encoding='utf-8'));v=d['verificar'];print(len(v),'verificadas ·',sum(1 for x in v if x.get('coincide')),'coinciden ·',sum(1 for x in v if x.get('coincide') is False),'NO coinciden ·',sum(1 for x in v if x.get('coincide') is None),'sin cruce · csv',d['csv_minutos'],'min')"
```
Expected: la mayoría coincide; `csv_minutos` menor a 15. Si hay muchas «sin cruce» de Riftbound, revisar que existan `catalogo/_cache/riftbound_groups.json` y los `riftbound_*_p.json`.

- [ ] **Step 4: Commit**

```bash
git add precios_resumen.py
git commit -m "precios_resumen.py: verificacion en vivo contra TCGplayer y CLI

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: `reportes.py`

**Files:**
- Create: `reportes.py`
- Create: `test_reportes.py`

**Interfaces:**
- Consumes: los JSON de salud, ventas y precios (contratos arriba); `mes_anterior` de `ventas.py`.
- Produces: `fmt(n, signo=False) -> str`; `fecha_larga("AAAA-MM-DD") -> "14 de octubre de 2026"`; `nombre_mes("AAAA-MM") -> str`; `inventario(productos, stock) -> {"valor","unidades","unidades_foil"}`; `nombre_base(dir, fecha, hhmm) -> str`; `reporte_anterior(dir, base_actual) -> dict|None`; `armar(fecha, salud, precios, ventas, inv) -> dict` (cualquiera de los tres puede ser `None`); `atencion(rep) -> list[str]`; `comparar(actual, anterior) -> dict|None`; `render_md(rep, comp, nombres: dict[id, nombre]) -> str`; `main(argv) -> int`. CLI: `python reportes.py [--salud F] [--precios F] [--ventas F] [--dir D]`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Crear `test_reportes.py`:

```python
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
```

- [ ] **Step 2: Correr y ver que fallan**

Run: `python -m unittest test_reportes -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'reportes'`

- [ ] **Step 3: Implementar**

Crear `reportes.py`:

```python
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
```

- [ ] **Step 4: Correr y ver que pasan**

Run: `python -m unittest test_reportes -v`
Expected: `Ran 16 tests ... OK`

- [ ] **Step 5: Todas las pruebas juntas**

Run: `python -m unittest test_salud test_ventas test_precios_resumen test_reportes`
Expected: `Ran 89 tests ... OK`

- [ ] **Step 6: Corrida real con lo que ya hay**

Run: `python ventas.py --solo-pedidos --salida reportes/_tmp/ventas.json`
Run: `python reportes.py --salud reportes/_tmp/salud.json --precios reportes/_tmp/precios.json --ventas reportes/_tmp/ventas.json --dir reportes/_prueba`
Expected: imprime el Markdown con las cinco secciones y «Este es el primer reporte»; crea `reportes/_prueba/AAAA-MM-DD.md` y `.json`. Después borrar `reportes/_prueba/` (era solo para probar; el historial real empieza con el primer `/reporte`).

- [ ] **Step 7: Commit**

```bash
git add reportes.py test_reportes.py
git commit -m "reportes.py: armar, comparar y guardar el reporte

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Agentes y comandos `/salud` y `/precios`

**Files:**
- Create: `.claude/agents/agente-salud.md`
- Create: `.claude/agents/agente-precios.md`
- Create: `.claude/skills/salud/SKILL.md`
- Create: `.claude/skills/precios/SKILL.md`

**Interfaces:**
- Consumes: `salud.py` (Task 3), `check_precios.py`, `precios_resumen.py` (Task 6).
- Produces: subagentes `agente-salud` y `agente-precios` (los usa `/reporte` con `subagent_type`); comandos `/salud` y `/precios`. Los agentes dejan su JSON en `reportes/_tmp/salud.json` y `reportes/_tmp/precios.json`.

- [ ] **Step 1: Crear `.claude/agents/agente-salud.md`**

```markdown
---
name: agente-salud
description: Revisa la salud de Reroll Hobby Store en producción (token, deploy, stock, cache-busting, pedidos, páginas). Solo lectura. Lo lanzan /salud y /reporte.
tools: Bash, Read
model: inherit
---

Sos el agente de salud de Reroll Hobby Store, la tienda TCG de Andrés en Cartago,
Costa Rica. Revisás que la tienda en producción esté sana y le explicás a Andrés,
en español con voseo tico, qué está mal y qué tiene que hacer.

## Reglas

- **Solo lectura.** No modifiques ningún archivo del repo. No corras git pull,
  fetch, commit ni push: quien te lanzó ya actualizó el repo.
- **Corré `salud.py` una sola vez.** Ya hace una petición por recurso a
  producción; repetirlo es una ráfaga, y Vercel bloquea la IP.

## Qué hacer

1. Desde la raíz del repo:
   `python salud.py --salida reportes/_tmp/salud.json`
   Sale con código 1 si hay algún rojo: eso es el resultado, no un error del script.
   Si sale con código 2, no pudo leer el repo: decilo y pará.
2. Respondé con:
   - Una línea: «🟢 N de 13 en orden», o los rojos primero.
   - Por cada 🔴 y 🟡: qué es y qué tiene que hacer Andrés, concreto (dónde clicar).
     Usá la guía de abajo.
   - La ruta `reportes/_tmp/salud.json`.

## Guía de arreglos

- **Token de GitHub (rojo):** la tienda no registra pedidos; los clientes igual le
  escriben por WhatsApp, pero sin número ni reserva. Vercel → reroll-hobby-store →
  Settings → Environment Variables: la fecha de `GITHUB_TOKEN` tiene que ser la del
  último cambio. Si se regeneró el token, pegarlo ahí → Save → Deployments → Redeploy.
- **Deploy (rojo):** el último push no llegó a producción. Vercel → Deployments: si el
  de arriba dice Error, abrir sus logs. Un bloque `functions`/`maxDuration` en
  `vercel.json` rompe el build (CLAUDE.md).
- **Stock ilimitado, negativo o foils sin stockf (rojo):** no reescribir
  `data/stock.json` a mano. Proponer `python make_stock.py --verificar` y esperar el
  OK de Andrés.
- **Páginas (rojo si es inicio o catálogo):** la tienda no vende. Revisar Vercel →
  Deployments y el último commit.
- **Pedidos vencidos:** Andrés los confirma o rechaza en el panel → 📦 Pedidos.
- **Cache-busting:** subir el `?v=` en `index.html` y `juego.html` al mismo número, o
  `CARTA_JS_V` en `make_cartas.py` y regenerar fichas (regla 2 de CLAUDE.md).
- **Fichas y stock:** `python make_stock.py` y `python make_cartas.py`.
- **productos.json sin stock:** alguien publicó con una versión vieja del panel;
  `Ctrl+Shift+R` en el panel y `python make_stock.py --limpiar`.
- **Repo privado:** GitHub → el repo → Settings → Change visibility → Private.
```

- [ ] **Step 2: Crear `.claude/agents/agente-precios.md`**

```markdown
---
name: agente-precios
description: Revisa los precios de Riftbound y One Piece contra TCGplayer y arma el resumen con rarezas y verificación en vivo. Nunca aplica ni publica. Lo lanzan /precios y /reporte.
tools: Bash, Read
model: inherit
---

Sos el agente de precios de Reroll Hobby Store, la tienda TCG de Andrés en Cartago,
Costa Rica. Revisás los precios contra TCGplayer y le explicás a Andrés, en español
con voseo tico, qué conviene actualizar.

## Reglas

- **NUNCA** corras `check_precios.py --aplicar`, ni git (pull, commit, push). Quien te
  lanzó ya actualizó el repo, y aplicar es decisión de Andrés.
- No edites `productos.json` ni `data/stock.json`.

## Qué hacer

1. `python check_precios.py` — tarda ~6 minutos; usá un timeout de 600000 ms.
   Escribe `reporte_precios.csv`.
2. `python precios_resumen.py --vivo --salida reportes/_tmp/precios.json`
3. Leé `reportes/_tmp/precios.json` y revisá:
   - `csv_minutos`: si es mayor a 15, el paso 1 no corrió bien; decilo.
   - `verificar`: si alguna tiene `coincide: false`, decí cuál, qué dice el reporte y
     qué dice TCGplayer en vivo. Si la diferencia pasa del 30 %, recomendá no aplicar
     esa carta.
4. Respondé con:
   - Cambios por juego y el neto en el inventario de Andrés.
   - Las que más suben y más bajan **en cartas que tiene** (con stock).
   - Lo destacado de la vitrina (stock 0).
   - Cada rareza, explicada: una caída fuerte en algo que tiene, cartas que salen del
     piso de ₡100 (es su primer precio, no una subida real), sets en preventa
     (conviene esperar al lanzamiento: Vendetta cayó 81 % ese día).
   - La ruta `reportes/_tmp/precios.json`.
   - Cerrá diciendo que aplicar requiere su «actualiza».
```

- [ ] **Step 3: Crear `.claude/skills/salud/SKILL.md`**

```markdown
---
name: salud
description: Revisa que Reroll Hobby Store esté sana en producción. Solo cuando Andrés escribe /salud.
disable-model-invocation: true
---

1. `git fetch origin` — solo actualiza las referencias; no toca los archivos.
2. `mkdir -p reportes/_tmp`
3. Lanzá el subagente `agente-salud` (herramienta Agent, `subagent_type: "agente-salud"`,
   `run_in_background: false`) con el prompt:
   «Revisá la salud de la tienda. El repo ya está actualizado con git fetch; no corras git.»
4. Mostrale a Andrés lo que devolvió. No arregles nada sin su OK.
```

- [ ] **Step 4: Crear `.claude/skills/precios/SKILL.md`**

````markdown
---
name: precios
description: Revisa los precios de Riftbound y One Piece contra TCGplayer; aplica y publica solo cuando Andrés dice «actualiza». Solo cuando Andrés escribe /precios.
disable-model-invocation: true
---

## Revisar

1. `git status --short`: si `productos.json` o `data/stock.json` tienen cambios sin
   commitear, avisale a Andrés y pará.
2. `git pull --ff-only origin main`
3. `mkdir -p reportes/_tmp`
4. Lanzá el subagente `agente-precios` (herramienta Agent,
   `subagent_type: "agente-precios"`, `run_in_background: false`) con el prompt:
   «Revisá los precios. El repo ya está actualizado; no corras git ni --aplicar.»
5. Mostrale el resumen y terminá preguntando: «¿Aplico todo, o querés dejar alguna
   carta afuera?»

## Aplicar — solo después del «actualiza» de Andrés

1. `git pull --ff-only origin main`
2. `python check_precios.py --aplicar` (timeout 600000 ms). Deja el respaldo en
   `productos_backup_precios.json`.
3. Si Andrés pidió dejar cartas afuera, restaurá su `price`/`foil` desde el respaldo:

   ```bash
   python - <<'EOF'
   import json
   FUERA = {"3729"}   # los ids que pidió Andrés
   back = {str(p["id"]): p for p in json.load(open("productos_backup_precios.json", encoding="utf-8"))}
   prod = json.load(open("productos.json", encoding="utf-8"))
   for p in prod:
       if str(p["id"]) in FUERA:
           p["price"] = back[str(p["id"])]["price"]
           if "foil" in back[str(p["id"])]:
               p["foil"] = back[str(p["id"])]["foil"]
   with open("productos.json", "w", encoding="utf-8") as f:
       json.dump(prod, f, ensure_ascii=False, indent=2)
       f.write("\n")
   EOF
   ```
4. Verificá, y si algo falla, pará y avisá:
   - `git diff --quiet data/stock.json` → no se tocó el stock.
   - `git diff productos.json | grep '^[+-] ' | grep -vE '"(price|foil)"'` → no devuelve
     nada: solo cambiaron precios.
   - `python -c "import json;print(sum(1 for p in json.load(open('productos.json',encoding='utf-8')) if (p.get('price') or 0)<=0))"` → `0`.
5. `git add productos.json` y commit con un mensaje que diga cuántos precios y de qué
   juegos, terminado en la línea `Co-Authored-By` habitual del proyecto.
6. `git push origin main` — el «actualiza» de Andrés es el OK para publicar.
7. Esperá el deploy: cada 20 s, hasta 10 min, bajá
   `https://rerollhobbystore.com/productos.json` y compará `price`/`foil` con el local.
   Una petición por vuelta, nunca en ráfaga. Reportá «0 diferencias» o qué difiere.
````

- [ ] **Step 5: Verificar que los comandos y agentes cargan**

Los skills y agentes de proyecto se cargan **al iniciar la sesión**. Si `/salud` no
aparece al escribir `/`, es eso y no un error: la prueba del comando queda para la
próxima sesión (Task 10). Mientras tanto, verificar el pipeline corriendo lo mismo que
el agente:

Run: `git fetch origin && mkdir -p reportes/_tmp && python salud.py --salida reportes/_tmp/salud.json`
Expected: lo mismo que en Task 3, Step 6.

Si `/salud` **sí** aparece: correrlo y verificar que el subagente responda con el estado
y la ruta del JSON, y que `git status --short` quede limpio.

- [ ] **Step 6: Commit**

```bash
git add .claude/agents/agente-salud.md .claude/agents/agente-precios.md .claude/skills/salud/SKILL.md .claude/skills/precios/SKILL.md
git commit -m "Agentes de salud y precios, comandos /salud y /precios

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Comando `/ventas`

**Files:**
- Create: `.claude/skills/ventas/SKILL.md`

**Interfaces:**
- Consumes: `ventas.py` (Task 4); extensión Claude in Chrome (`tabs_context_mcp`, `tabs_create_mcp`, `navigate`, `javascript_tool`, `tabs_close_mcp`).
- Produces: `/ventas`; respaldo `reportes/ventas-AAAA-MM-DD.json`; `reportes/_tmp/ventas.json`. `/reporte` reutiliza sus pasos 2–7.

- [ ] **Step 1: Crear `.claude/skills/ventas/SKILL.md`**

````markdown
---
name: ventas
description: Reporte de ingresos y ventas de Reroll, leyendo la caja del panel en el Chrome de Andrés. Solo cuando Andrés escribe /ventas.
disable-model-invocation: true
---

## Reglas

- **La caja es de solo lectura.** No escribas en `localStorage` salvo con el OK
  explícito de Andrés para ese caso puntual (paso 9).
- El respaldo y los resultados van a `reportes/`, que es local e ignorado por git.

## Pasos

1. `git pull --ff-only origin main`, para tener `data/pedidos.json` al día.
   (Si te llamó `/reporte`, ya lo hizo: saltealo.)
2. `mkdir -p reportes/_tmp`. Conectá Chrome con `tabs_context_mcp`
   (`createIfEmpty: true`). Si después de dos intentos no conecta, andá al paso 7,
   «sin caja».
3. `tabs_create_mcp` y `navigate` a `https://rerollhobbystore.com/admin.html`.
4. `javascript_tool`: `localStorage.getItem('reroll_sales') || '[]'`
5. Guardá ese texto **tal cual** en `reportes/ventas-AAAA-MM-DD.json` (fecha de hoy)
   y verificá que sea JSON:
   `python -c "import json;print(len(json.load(open('reportes/ventas-AAAA-MM-DD.json',encoding='utf-8'))),'entradas')"`
6. Cerrá la pestaña con `tabs_close_mcp`.
7. Corré:
   - con caja: `python ventas.py reportes/ventas-AAAA-MM-DD.json --salida reportes/_tmp/ventas.json`
   - sin caja: `python ventas.py --solo-pedidos --salida reportes/_tmp/ventas.json`
8. Presentale a Andrés (leyendo `reportes/_tmp/ventas.json`): ingresos del mes contra el
   anterior, últimos 7 días, cantidad de ventas, ticket promedio, web contra directas,
   lo que más vendió, y los pedidos (pendientes, vencidos). Si no hubo caja, decilo
   claramente. Si `sin_anotar` no está vacío, listalo y **ofrecé** anotarlo.
9. **Solo si Andrés acepta anotar un pedido:**
   - `python ventas.py --anotar R-XXXX` → imprime las entradas exactas que habría
     puesto el ✓ del panel.
   - Abrí el panel en Chrome y corré con `javascript_tool`, reemplazando `NUEVAS` y
     `R-XXXX`:

     ```js
     (function(){
       var nuevas = NUEVAS;   // la lista que imprimió ventas.py --anotar
       var canal = 'Pedido web R-XXXX';
       var s = JSON.parse(localStorage.getItem('reroll_sales') || '[]');
       if (!Array.isArray(s)) return 'ABORTADO: reroll_sales no es una lista';
       if (s.some(function(v){ return v.channel === canal; })) return 'ABORTADO: ese pedido ya está en la caja';
       localStorage.setItem('reroll_sales_backup_' + Date.now(), JSON.stringify(s));
       var antes = s.length;
       var id = s.reduce(function(m, v){ return Math.max(m, v.id || 0); }, 0);
       nuevas.forEach(function(v){ s.push({id: ++id, name: v.name, qty: v.qty, price: v.price, date: v.date, channel: v.channel}); });
       localStorage.setItem('reroll_sales', JSON.stringify(s));
       return antes + ' → ' + s.length + ' entradas';
     })()
     ```
   - Confirmale a Andrés cuántas entradas y cuánta plata se agregaron, y cerrá la pestaña.
````

- [ ] **Step 2: Corrida real (en el Chrome de Andrés)**

Seguir los pasos 2 a 8 a mano.
Expected:
- `reportes/ventas-AAAA-MM-DD.json` con la misma cantidad de entradas que el panel
  (182 o más).
- `reportes/_tmp/ventas.json` con `"caja_leida": true`.
- La caja **intacta**: correr de nuevo el paso 4 y comparar la cantidad de entradas.
- `git status --short` limpio.

- [ ] **Step 3: Commit**

```bash
git add .claude/skills/ventas/SKILL.md
git commit -m "Comando /ventas: lee la caja del panel en Chrome y la respalda

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Coordinador `/reporte`, prueba completa y documentación

**Files:**
- Create: `.claude/skills/reporte/SKILL.md`
- Modify: `CLAUDE.md` (sección nueva, antes de `## Build / deploy`)
- Modify: `SESSIONS.md` (entrada nueva arriba)

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: `/reporte`.

- [ ] **Step 1: Crear `.claude/skills/reporte/SKILL.md`**

```markdown
---
name: reporte
description: Coordinador — corre precios, salud y ventas y entrega un reporte único de Reroll, guardado en reportes/. Solo cuando Andrés escribe /reporte.
disable-model-invocation: true
---

1. `git status --short`: si `productos.json` o `data/stock.json` tienen cambios sin
   commitear, avisá (no frena).
2. `git pull --ff-only origin main` — una sola vez; los agentes no corren git.
3. `mkdir -p reportes/_tmp` y borrá los `reportes/_tmp/*.json` viejos, para no mezclar
   con una corrida anterior.
4. **Ventas:** seguí los pasos 2 a 7 de `.claude/skills/ventas/SKILL.md` (sin el
   `git pull`, ya hecho). Va ANTES que los agentes: mientras corren en primer plano esta conversación queda esperando, y lanzarlos en segundo plano les recorta herramientas (documentación de Claude Code). Por eso no se hace «mientras tanto», como decía el diseño.
5. **En UN SOLO mensaje**, lanzá los dos subagentes (herramienta Agent,
   `run_in_background: false`, así corren en paralelo):
   - `subagent_type: "agente-precios"` — «Revisá los precios. El repo ya está
     actualizado; no corras git ni --aplicar.»
   - `subagent_type: "agente-salud"` — «Revisá la salud de la tienda. El repo ya está
     actualizado; no corras git.»
6. Armá el reporte; si un agente falló y su JSON no existe, omití ese argumento
   (`reportes.py` lo marca como faltante):
   `python reportes.py --salud reportes/_tmp/salud.json --precios reportes/_tmp/precios.json --ventas reportes/_tmp/ventas.json`
7. Mostrale a Andrés el Markdown que imprime `reportes.py` y, debajo, las explicaciones
   de los agentes para cada 🔴 y 🟡.
8. Terminá con una pregunta, nunca con una acción. Si hay cambios de precios en cartas
   que tiene: «¿Aplico los precios?». Si dice que sí, seguí «Aplicar» de
   `.claude/skills/precios/SKILL.md`. Si `sin_anotar` no está vacío, ofrecé anotar
   (paso 9 de `.claude/skills/ventas/SKILL.md`).
```

- [ ] **Step 2: Documentar en `CLAUDE.md`**

Agregar antes de `## Build / deploy`:

```markdown
## Agentes (comandos que Andrés llama a mano)

Diseño: `docs/superpowers/specs/2026-10-14-agentes-reroll-design.md`.

| Comando | Qué hace |
|---|---|
| `/precios` | revisa precios de Riftbound y One Piece; aplica y publica solo tras «actualiza» |
| `/salud` | 13 chequeos de producción, cada uno nacido de un incidente real |
| `/ventas` | lee la caja del panel en Chrome, la respalda y arma las métricas |
| `/reporte` | corre los tres y guarda el reporte en `reportes/AAAA-MM-DD.md` |

- **Scripts con pruebas:** `salud.py`, `ventas.py`, `precios_resumen.py`, `reportes.py`.
  Correr `python -m unittest test_salud test_ventas test_precios_resumen test_reportes`
  después de tocarlos.
- **`reportes/` va en `.gitignore`**: tiene montos de la caja y el repo es público.
- **Los agentes no corren git:** la skill actualiza el repo antes de lanzarlos.
- **`salud.py` lee `origin/main` con `git show`**: hay que hacer `git fetch` antes.
- **Ventas (transacción):** todas las entradas de un `Pedido web R-XXXX` son UNA venta;
  cada entrada directa es una. El valor del inventario se calcula igual que el panel.
```

- [ ] **Step 3: Entrada en `SESSIONS.md`**

Agregar arriba de la entrada más reciente:

```markdown
## 2026-10-14 (22) — Agentes: /precios, /salud, /ventas y /reporte
- **Cuatro comandos que Andrés llama a mano** (no hay programación automática, por decisión suya). Diseño en `docs/superpowers/specs/2026-10-14-agentes-reroll-design.md`, plan en `docs/superpowers/plans/2026-10-14-agentes-reroll.md`.
- **Lo mecánico en scripts con pruebas** (`salud.py`, `ventas.py`, `precios_resumen.py`, `reportes.py`, 89 pruebas con `unittest`); el criterio en dos subagentes (`agente-salud`, `agente-precios`) que corren en paralelo.
- **`/salud`:** 13 chequeos, cada uno por un incidente real — el token vencido del 6 de agosto, el build roto por `maxDuration`, el stock que quedó «ilimitado», el caché que sirvió una `carta.js` vieja.
- **`/ventas`:** lee la caja del `localStorage` del Chrome de Andrés, **la respalda** en `reportes/` cada vez (antes vivía en un solo navegador), y detecta pedidos confirmados que faltan en la caja (pasó dos veces: ₡30.500 y ₡28.100).
- **`/reporte`:** guarda historial en `reportes/` (ignorado por git) y compara contra el anterior.
- **Tokens sin vencimiento:** `reroll-pedidos` se regeneró con «No expiration». En el camino, `GITHUB_TOKEN` no llegó a guardarse en Vercel y la API dio 401 hasta que se pegó bien.
- **Pendiente de Andrés:** pasar el repo a privado (tiene datos de clientes en el historial), regenerar `Reroll panel` sin vencimiento, borrar `reroll deploy`.
```

- [ ] **Step 4: Todas las pruebas**

Run: `python -m unittest test_salud test_ventas test_precios_resumen test_reportes`
Expected: `Ran 89 tests ... OK`

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/reporte/SKILL.md CLAUDE.md SESSIONS.md
git commit -m "Coordinador /reporte y documentacion de los agentes

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 6: Prueba de aceptación con Andrés**

1. Pedirle a Andrés el OK para el push (regla 4). Los comandos funcionan en local
   igual, pero el push deja los archivos en GitHub.
2. Pedirle que abra **una sesión nueva** (los skills se cargan al iniciar) y escriba
   `/reporte`.
3. Expected:
   - Corre ventas, lanza los dos agentes en paralelo y entrega el reporte en ~8 minutos.
   - El reporte arranca por «Lo que necesita tu atención».
   - Dice «Este es el primer reporte».
   - Quedan creados `reportes/AAAA-MM-DD.md`, `.json` y `reportes/ventas-AAAA-MM-DD.json`.
   - `git status --short` queda limpio.
   - Termina con una pregunta, no aplica nada solo.
4. Correr `/reporte` una segunda vez el mismo día: el archivo nuevo es
   `AAAA-MM-DD_HHMM` y la sección «Contra el reporte anterior» compara con el primero.
