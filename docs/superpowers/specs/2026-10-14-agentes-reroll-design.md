# Agentes de Reroll — diseño

**Fecha:** 2026-10-14 · **Estado:** aprobado por secciones en el chat, pendiente de revisión del documento

## Objetivo

Cuatro agentes que Andrés llama cuando quiere, para dejar de improvisar
cada revisión:

| Comando | Qué hace |
|---|---|
| `/precios` | revisa los precios de Riftbound y One Piece contra TCGplayer |
| `/salud` | revisa que la tienda en producción esté sana |
| `/ventas` | arma el reporte de ingresos y ventas |
| `/reporte` | corre los tres y entrega un reporte único |

**Criterio de éxito:** con un comando, Andrés sabe en minutos si la tienda
funciona, cuánto vendió y qué precios conviene actualizar, sin que nada se
publique a producción sin su OK.

## Decisiones tomadas (con Andrés, en el chat)

1. **Se disparan a mano.** No hay programación automática; Andrés los llama
   desde la conversación.
2. **Las ventas salen de su Chrome.** La sección Ventas del panel vive en el
   `localStorage` del navegador, no en el repo; se lee con la extensión
   Claude in Chrome. Los pedidos sí salen de `data/pedidos.json`.
3. **Reporte en el chat + historial guardado** en `reportes/`, en la PC de
   Andrés y fuera del repo.
4. **Agentes en paralelo + script** para la salud (ver Arquitectura).
5. **Precios: todas las cartas siguen al mercado.** No hay precios
   protegidos (Andrés lo pidió explícitamente, Ezreal incluido).
6. **Los tokens de GitHub pasan a «No expiration».** Por eso salud no avisa
   vencimientos por calendario: solo comprueba que el token funcione.

## Reglas que no se negocian

1. **Ningún agente publica a producción.** El de precios revisa y presenta;
   aplicar y hacer push ocurre solo cuando Andrés dice «actualiza»
   (regla 4 de CLAUDE.md).
2. **Salud y ventas son de solo lectura sobre la tienda.** Nunca modifican
   el código, el inventario, el stock, los pedidos ni la caja del navegador.
   Lo único que escriben es en `reportes/` (local). Si encuentran algo para
   corregir, lo ofrecen y esperan OK.
3. **Nada con datos de clientes ni montos de la caja va al repo.** El repo
   es público hoy; `reportes/` va en `.gitignore`.
4. **Pocas consultas a producción.** Una por cosa a verificar. Una ráfaga de
   ~30 `curl` ya activó el Vercel Security Checkpoint contra la IP de Andrés.

## Arquitectura

```
/reporte  (skill coordinador — conversación principal)
   ├─► agente «precios»  ──┐  (subagentes, EN PARALELO)
   ├─► agente «salud»    ──┤
   └─► ventas  (lo hace el coordinador mientras tanto: usa el Chrome
       de Andrés, y dos agentes compitiendo por el navegador es frágil)
          │
          ▼
   junta los tres → resume en el chat → guarda reportes/AAAA-MM-DD.*
```

### Archivos

| Archivo | Rol |
|---|---|
| `.claude/agents/precios.md` | subagente: procedimiento de revisión de precios |
| `.claude/agents/salud.md` | subagente: corre `salud.py` e interpreta |
| `.claude/skills/precios/SKILL.md` | comando `/precios` → lanza el agente; flujo de aplicar |
| `.claude/skills/salud/SKILL.md` | comando `/salud` → lanza el agente |
| `.claude/skills/ventas/SKILL.md` | comando `/ventas` → procedimiento de ventas |
| `.claude/skills/reporte/SKILL.md` | comando `/reporte` → coordinador |
| `salud.py` | chequeos mecánicos; salida legible + JSON |
| `test_salud.py` | pruebas de `salud.py` |
| `reportes/` | historial local (en `.gitignore`) |

## Agente de salud

`salud.py` hace los chequeos; el agente lo corre, lo interpreta y, ante un
rojo, dice qué hacer. **Cada chequeo existe por un incidente real.**

### Chequeos

**🔴 Críticos** — cuestan ventas

| Chequeo | Cómo | Incidente |
|---|---|---|
| Token vivo | `GET api/reservas` trae `ts`. Si trae `err` (o no trae `ts`), rojo con el motivo | 2026-08-06: token vencido, checkout caído horas |
| Deploy llegó | tras `git fetch`, `productos.json` y `data/stock.json` en producción = los de `origin/main`. Si el último commit tiene menos de 3 min, amarillo «deploy en curso» en vez de rojo | `maxDuration` rompió el build en silencio |
| Sin stock ilimitado | ninguna entrada de `stock.json` con `stock: null` | regeneración que dejó 8.088 cartas vendibles |
| Sin stock negativo ni foils fantasma | `stock ≥ 0`; toda carta con `foil` tiene `stockf` | vender lo que no existe |

**🟡 Avisos**

| Chequeo | Cómo |
|---|---|
| Pedidos vencidos sin resolver | `estado: pendiente` con más de 48 h |
| Cache-busting alineado | mismo `?v=` en index y juego; `carta.js?v=` de las fichas = `CARTA_JS_V` |
| Toda carta con ficha y entrada de stock | `cartas.json` y `stock.json` cubren todo `productos.json` |
| `productos.json` sin campo stock | el stock vive solo en `data/stock.json` |

**🟢 Rutina:** responden inicio, catálogo, panel, una ficha al azar, sitemap
y robots; el 404 devuelve HTTP 404; sin precios ≤ 0; sin IDs duplicados.

**Repo privado:** consulta anónima a `api.github.com/repos/andresloria/reroll-hobby-store`.
Si responde 404, es privado (verde). Si responde 200 con `private: false`,
amarillo «el repo sigue público» hasta que Andrés lo cambie.

### Diseño de `salud.py`

- Cada chequeo es una función que recibe datos y devuelve
  `{nombre, nivel: rojo|amarillo|verde, detalle}`. La lectura de red y
  archivos va aparte, así cada chequeo se prueba con datos falsos.
- Salida: tabla legible por defecto; `--json` para que la lea el agente.
- Código de salida `1` si hay algún rojo.
- **No necesita claves:** usa solo endpoints públicos.
- Una consulta por recurso; reintenta una vez ante error de red.

## Agente de precios

1. `git pull --ff-only`
2. `python check_precios.py` en modo solo-reporte
3. **Verifica en vivo** (`mpapi.tcgplayer.com/.../pricepoints`):
   - las 10 de mayor impacto `|diferencia × stock|`
   - todas las que cambian y valen ≥ ₡100.000
4. **Marca rarezas:**
   - caída > 60 % en una carta con stock
   - sale del piso de ₡100 (primer precio, no subida real)
   - set con `publishedOn` futuro o de hace menos de 7 días (preventa)
   - lo verificado en vivo que no coincide con el reporte
5. **Devuelve:** cambios por juego; subidas y bajadas en cartas con stock;
   destacados de la vitrina; rarezas; impacto neto en el inventario.
6. **Se detiene.** No aplica ni publica.

**Al recibir «actualiza»** (en la conversación principal): aplicar
(`check_precios.py --aplicar`), verificar que el diff solo toque
`price`/`foil` y que `stock.json` no cambió, commit, push, y confirmar
producción con 0 diferencias.

## Ventas

1. Abrir el panel en Chrome y leer `localStorage.reroll_sales` (solo lectura).
2. Leer `data/pedidos.json`.
3. **Reportar:** ingresos del mes vs. mes anterior; últimos 7 días;
   cantidad de ventas; ticket promedio; web vs. en persona; cartas más
   vendidas por ₡ y por unidades; pedidos pendientes, vencidos y rechazados.

   Definiciones (Ventas guarda **una entrada por carta**, no por compra):
   - **Venta (transacción):** todas las entradas con el mismo canal
     `Pedido web R-XXXX` cuentan como una; cada entrada con otro canal
     cuenta como una venta en persona.
   - **Ticket promedio:** ingresos ÷ cantidad de ventas así definidas.
   - **Mes:** por la fecha de la entrada (`AAAA-MM-DD`), mes calendario.
4. **Ventas sin anotar:** todo pedido confirmado sin entradas en Ventas con
   su canal → «R-XXXX confirmado, ₡X por anotar». Ofrece anotarlo replicando
   lo que hace el ✓ del panel (una entrada por línea, canal
   `Pedido web R-XXXX`, fecha del pedido); solo con OK.
5. **Respaldo:** guardar `reroll_sales` en `reportes/ventas-AAAA-MM-DD.json`.
6. **Sin Chrome:** reportar solo lo de los pedidos y avisar claramente que
   la caja no se pudo leer.

## Coordinador (`/reporte`)

1. `git pull --ff-only`
2. Lanzar los agentes `precios` y `salud` en paralelo.
3. Mientras trabajan, hacer ventas.
4. Juntar y presentar, **empezando por lo que necesita atención**, en este
   orden: rojos de salud → ventas sin anotar → pedidos esperando → impacto
   de precios pendiente → amarillos de salud.
5. Comparar contra el reporte anterior más reciente en `reportes/`.
6. Guardar `AAAA-MM-DD.md` y `AAAA-MM-DD.json` (si ya existe el del día,
   se agrega la hora: `AAAA-MM-DD_HHMM`).
7. Terminar con una pregunta («¿Aplico los precios?»), nunca con una acción.

**Si un agente falla**, el reporte sale con los demás e indica qué faltó y
por qué.

### `reportes/AAAA-MM-DD.json`

```json
{
  "fecha": "2026-10-14",
  "inventario": { "valor": 1935500, "unidades": 5757, "unidades_foil": 497 },
  "ventas": {
    "mes": "2026-10", "ingresos_mes": 0, "ventas_mes": 0,
    "ticket_promedio": 0, "ingresos_mes_anterior": 0, "ultimos_7_dias": 0,
    "caja_leida": true
  },
  "pedidos": { "pendientes": 0, "vencidos": 0, "sin_anotar": [] },
  "salud": { "rojos": 0, "amarillos": 0, "verdes": 0, "detalle": [] },
  "precios": { "cambios_con_stock": 0, "neto_inventario": 0, "aplicados": false },
  "precio_mercado": { "<id>": 0 }
}
```

`precio_mercado` guarda, solo para las cartas con stock, el precio de
TCGplayer según la revisión (el actual si no cambió). Es lo que permite
responder «¿cómo vino tal carta el último mes?».

## Cómo se prueba

- **`salud.py`** con pruebas (`test_salud.py`): cada chequeo con un caso que
  pasa y uno que falla — token sin `ts`, `stock: null`, stock negativo,
  foil sin `stockf`, `?v=` desalineados, pedido vencido, carta sin ficha,
  deploy desfasado.
- **Agentes y comandos:** una corrida real de cada uno contra producción,
  revisando que el resultado coincida con lo verificado a mano.
- **Que nada escriba:** tras `/salud`, `/ventas` y `/reporte`, `git status`
  queda limpio (`reportes/` está ignorado) y la caja del navegador tiene la
  misma cantidad de entradas y el mismo total que antes.

## Fuera de alcance

- Programación automática (corren a mano, por decisión de Andrés).
- Quitar el token del panel haciéndolo publicar por la API: el catálogo
  pesa 2,5 MB y chocaría con el límite de 10 s de Vercel.
- Página web del reporte.
- Guardar Ventas en el repo.

## Prerrequisitos (no bloquean la construcción)

- Regenerar `reroll-pedidos` y `Reroll panel` con «No expiration»; borrar
  `reroll deploy`.
- Pasar el repo a privado.
