# Reroll Hobby Store — guía del proyecto

Tienda TCG (Cartago, Costa Rica) de **Andrés** (`andresloria`). Vende singles + sellado (ÉL vende, no es marketplace). Precios en ₡. Voseo tico cálido. Juegos: One Piece (foco de lanzamiento), Riftbound, Pokémon, Magic, Yu-Gi-Oh, Weiss Schwarz.

## Stack (IMPORTANTE)
- **Sitio estático: HTML + CSS + JavaScript vanilla. SIN build, SIN React/Tailwind/TypeScript, SIN node/npm.**
- No se pueden "integrar componentes shadcn/React" tal cual: hay que **reescribir el efecto en vanilla JS**. Librerías externas solo por `<script>` CDN si hace falta.
- Python disponible solo para: servir local y scripts de assets (Pillow).
- **Única excepción al "sin backend": `api/`** — funciones serverless de Vercel (Node CommonJS, CERO dependencias, sin package.json) para el sistema de pedidos/reservas. No agregar npm ni build por esto.

## Archivos
- `index.html` — home. `juego.html` — catálogo por juego (`?g=<TCG>`). `admin.html` — panel privado (clave `reroll`). `vintage.html` — muestra aparte.
- `css/styles.css` y `js/app.js` — **mantener SEPARADOS**.
- `productos.json` — inventario real (fuente de verdad). **Reconstruir SIEMPRE con Python**, nunca con merge de líneas de git (rompe/duplica).
- `assets/` — `logo.png` (dado mascota d20), `favicon.png`, `og-image.jpg`, `arts/` (arte por juego, webp optimizados), `logos/`, `fonts/` (woff2 auto-hospedadas).
- `make_art.py` / `make_og.py` / `make_favicon.py` — generadores de assets con Pillow. Fuentes sin optimizar van al `.gitignore`.
- `carta/<slug>.html` — **detalle por carta (estático, pre-generado)**. `cartas.json` — índice `id → {slug,…}` que usa `js/app.js` para enlazar el grid al detalle. `js/carta.js` — lightbox + re-hidrata precio/stock. `404.html` — not-found branded (Vercel lo sirve solo).
- `make_cartas.py` — **build de las páginas de detalle.** Cruza `productos.json` + los CSV ricos de `Riftbound_Cards/<Set>/*_cards.csv` por `image_url` (efecto, rareza, dominio, energía, might, nº de coleccionista, ilustrador). **Re-correr `python make_cartas.py` cada vez que cambia el inventario** (regenera `carta/`, `cartas.json` y `sitemap.xml`; los HTML son DERIVADOS, nunca editar a mano). No toca `productos.json`.
- `make_promos_rb.py` — **agrega los PROMOS de Riftbound al inventario** (Organized Play, Judge, Promotional de TCGplayer/TCGCSV cat 89) como set **"Promos"**, stock 0. Filtra sellados y ultra-raros de evento `(Metal)/(Prize Wall)/(Champion)/(Top 8)`. Precio = market foil × 520 + redondeo escalonado. La imagen se toma de la carta BASE de Riot cruzando por **número+set** (el CDN de TCGplayer bloquea hotlinking). Dry-run por defecto; `--aplicar` escribe `productos.json` (indent=2, backup `productos_backup_promos.json`) → **después correr `python make_cartas.py`** para las fichas. Re-ejecutable (dedup por nombre en set "Promos").
- `make_catalogo.py` — **catálogo maestro del panel** (`catalogo/<juego>.json` liviano + `<juego>_rich.json` con efecto/atributos, keyed por img). **5 juegos:** Riftbound y One Piece COMPLETOS; **Pokémon/Magic/Yu-Gi-Oh solo los 12 sets más nuevos** (por `groupId` desc + piso `min_pub`; sus catálogos completos serían gigantes). Riftbound usa **imágenes de Riot** (las mismas del inventario, cruce por número+set) para que el panel reconozca cartas ya registradas por img; los demás usan TCGplayer (consistente con su inventario). Singles en Magic/YGO/PKM = tiene `Rarity` y NO `UPC` (su sellado sí trae extendedData). Precio base = 1º disponible de Normal/1st Edition/Holofoil/…; variante `foil` = Foil (MTG) / Reverse Holofoil (PKM). ⚠️ en `make_cartas.py` el `_rich` del catálogo solo RELLENA huecos (`setdefault`) — los CSVs de RB mandan (si pisara, cambiarían los slugs/URLs de las fichas).
- `sitemap.xml` — DERIVADO por `make_cartas.py` (`write_sitemap`): home + `juego.html?g=<juego con inventario>` + cada carta. No editar a mano. `robots.txt` (estático) lo referencia y bloquea `/admin.html`.
- **Analytics:** Google Analytics 4 (gtag.js, ID `G-X6LMX9VR0Y`) en el `<head>` de index/juego/404 + plantilla de cartas; `admin.html` excluido. En `make_cartas.py` las llaves del snippet van escapadas `{{ }}` (la plantilla usa `.format()`).
- **Google Search Console:** verificación por meta tag en el `<head>` de **index.html**: `<meta name="google-site-verification" content="_6DX60aqNivRzGGvFqaIqbOsWTtpV53mqTG60wBe4U0" />`.
- **Foil (Riftbound commons/uncommons):** campo opcional `foil` (₡) en `productos.json` = precio foil; su presencia habilita el toggle Normal/Foil en catálogo/ficha/carrito (variante de carrito por `key` `id`/`id_f`) y se edita en el panel. Precios foil de TCGplayer (API `mpapi.tcgplayer.com/v2/product/<id>/pricepoints`) × ₡520 + el mismo redondeo escalonado. Rare/Epic/Showcase ya son foil-only (no llevan `foil`).
- **Stock foil aparte:** campo `stockf` en `productos.json` = unidades de la variante foil. **⚠️ Si NO está definido, el foil está AGOTADO (0) — NUNCA hereda el stock normal.** (La regla vieja de heredar creaba "foils fantasma": 118 cartas con precio foil que Andrés no tenía físicamente se veían comprables; migrado 2026-07-12 con `stockf: 0` explícito, backup `productos_backup_foilstock.json`.) La tienda (card/quick-view/ficha/carrito), la API (`stockVariante`) y el panel respetan esa semántica; el panel edita el stock foil con el stepper ✨ FOIL (sin definir se muestra 0).
- **📦 PEDIDOS / RESERVAS (api/):** el checkout hace `POST api/pedido` → el pedido queda **pendiente 48 h** en `data/pedidos.json` (el repo ES la base de datos, vía GitHub Contents API) y esas unidades se **reservan**: la tienda resta `GET api/reservas` del stock visible (app.js `applyReservas` + carta.js). El panel (`admin.html` → sección 📦 Pedidos, header `x-panel-key`) lista pedidos y por cada uno: **quitar línea** (libera al instante), **rechazar**, o **✓ confirmar** → `api/pedido-accion` descuenta stock en `productos.json` del repo (commit + deploy) y el panel espeja el descuento local + registra en Ventas. Reservas expiran solas a las 48 h (calculado en lectura, sin cron). **Env vars en Vercel: `GITHUB_TOKEN` (contents RW del repo) y `PANEL_KEY` (clave de la bandeja)** — sin ellas la API responde vacío/503 y la tienda funciona normal (igual que en local, donde no hay `/api`). `api/_lib.js` = helpers compartidos; archivos >1MB (productos.json) se leen con sha-del-listado + media type raw (las dos peticiones van **en paralelo**: confirmar hace 2 lecturas y andaba rozando el límite de tiempo). **NO editar `data/pedidos.json` a mano** — el ✓ del panel descuenta stock Y registra la venta en Ventas; si se toca por fuera, la venta NO queda en la caja (Ventas vive en el localStorage del navegador, no en el repo).
  - ⏱️ **Confirmar tarda 5-11 s** (lee productos.json de 1.4 MB y lo reescribe con un PUT de 1.9 MB en base64) contra el límite de **10 s** del plan. Si alguna vez se corta: `L.stockYaDescontado(pedId)` mira el historial de commits de `productos.json` buscando `Pedido <id> confirmado:` y **evita el doble descuento** al reintentar. El panel además re-consulta el pedido y avisa el estado real. **Reintentar es seguro.** La solución de fondo sería adelgazar `productos.json`.
- **📊 STOCK APARTE (`data/stock.json`)** — el stock **NO vive en `productos.json`**. Formato `{"<id>": [stock, stockf]}` (stockf `null` = la carta no tiene foil), ~66 KB. Lo genera **`make_stock.py`** (`--limpiar` además quita stock/stockf de productos.json; `--verificar` compara ambos archivos). **Por qué:** confirmar un pedido reescribía `productos.json` entero (1,6 MB → PUT de 2,1 MB en base64) contra el límite de **10 s** de Vercel — tardaba 6-12 s y a veces se cortaba; ahora el PUT es de 66 KB y el tiempo **ya no depende de cuántas cartas tenga el catálogo**.
  - **Patrón: unir al cargar, separar al guardar.** `js/app.js` (`applyStock`), `js/carta.js`, `admin.html` y `make_cartas.py` fusionan stock.json sobre productos.json al leer, así toda la lógica interna sigue usando `p.stock`/`p.stockf` igual que antes. El panel al publicar sube **dos archivos**: primero `data/stock.json`, después `productos.json` (sin stock).
  - ⚠️ **Fail-closed:** si `data/stock.json` no carga, todo queda en **0 (agotado)**, nunca "ilimitado". Es preferible mostrar de menos que vender algo que no existe.
  - ⚠️ Al agregar cartas nuevas a `productos.json`, **correr `python make_stock.py`** para que tengan entrada de stock (si no, salen agotadas). `make_stock.py --verificar` avisa si hay cartas sin entrada o entradas huérfanas.
  - La API usa `L.readStock()` / `L.writeStock()` / `L.stockDe()` / `L.restarStock()` de `api/_lib.js`; `stockYaDescontado` ahora mira los commits de `data/stock.json`.
- **`SESSIONS.md`** — bitácora legible de todas las sesiones (backup histórico). Actualizar al cerrar una tanda de trabajo.
- **`EXPANSIONES.md`** — **playbook para agregar una expansión nueva** (TCGCSV → catálogo → productos.json a stock 0 → fichas → integridad → precios → push). Probado con Vendetta.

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
- **`.claude/agents/` y `.claude/skills/` se versionan**; el resto de `.claude/` (settings.local.json, launch.json) sigue ignorado.
- **Los agentes y comandos nuevos cargan al abrir una sesión**: no aparecen en la sesión que los creó.
- **Claude in Chrome: `javascript_tool` corta las respuestas en ~1.000 caracteres.** Para leer algo largo (la caja), ponerlo en la página y leerlo con `get_page_text`, verificando con una huella SHA-256.

## Build / deploy
- **Local:** `python -m http.server 5500` (o las herramientas de preview).
- **Producción:** Vercel auto-deploy al hacer `git push origin main` (~1 min). Repo: `github.com/andresloria/reroll-hobby-store`. Credenciales de git cacheadas en la PC (push directo funciona).
- **Dominio:** rerollhobbystore.com (registrado en Netlify, hosteado en Vercel; Netlify solo DNS).
- **`vercel.json` — headers de caché y seguridad.** Vercel SIN este archivo sirve TODO con `max-age=0, must-revalidate` (fuentes, CSS, JS e imágenes incluidas): cada visita revalidaba las ~50 peticiones y Lighthouse lo castigaba. Ahora `/assets/`, `/css/` y `/js/` van con **`max-age=31536000, immutable`** (1 año); `productos.json`/`cartas.json` siguen revalidando siempre (stock fresco) y `/api/` va `no-store`. También pone HSTS, `nosniff`, `Referrer-Policy` y `X-Frame-Options`.
  - 🚫 **NO agregar un bloque `functions` con `maxDuration`.** Se probó (para darle más tiempo a confirmar pedidos) y **Vercel lo rechaza en este plan: el build falla y NINGÚN push llega a producción** — el sitio se queda sirviendo el deploy viejo y parece que los cambios "no salen". Se detecta así: pusheás algo visible (ej. una línea en `admin.html`) y a los 2 min sigue el archivo anterior. Se arregla quitando el bloque.
  - ⚠️ **Con caché inmutable, cambiar un archivo sin cambiarle la URL NO le llega a quien ya lo tenga.** Para `css/styles.css` y `js/app.js` eso ya lo resuelve el `?v=N` (por eso subirlo es obligatorio, ver regla 2). **Para IMÁGENES y FUENTES no hay `?v`: si cambiás una, hay que RENOMBRARLA** (`logo.webp` → `logo-v2.webp`) o quedará congelada hasta un año en los navegadores que ya la bajaron.
- **`optimizar_logos.py`** — reescala los logos de juego (tiles) y la marca al tamaño en que de verdad se muestran, eligiendo entre WebP y PNG el más liviano. Bajó los logos de **352 KB a 141 KB**. Si se agrega un logo nuevo grande, agregarlo al script y correrlo; después actualizar `logoLight` + `lw`/`lh` en `js/app.js` (las dimensiones declaradas TIENEN que coincidir con el archivo real o se producen saltos de layout/CLS).

## Reglas — SIEMPRE
1. **Preview antes de tocar UI:** mostrar un mockup/preview visual y **esperar OK del usuario** antes de editar código de UI. (El `preview_screenshot` se cuelga con animaciones infinitas → inyectar `*{animation:none!important}` antes de capturar, o verificar por `preview_eval`/datos.)
2. **Cache-busting OBLIGATORIO:** al cambiar `css/styles.css` o `js/app.js`, subir el `?v=N` en **index.html Y juego.html**. **Si cambiás `js/carta.js`, subir `CARTA_JS_V` en `make_cartas.py` y regenerar las fichas** (si no, con la caché inmutable de Vercel el navegador puede servir la versión vieja hasta un año — y una `carta.js` vieja no sabe leer `data/stock.json`, así que mostraría todo como disponible). (`sed -i 's/?v=NN/?v=MM/g' index.html juego.html`). Si se desincronizan, alinear ambos al mismo número.
   - **REGLA DE ESPEJO (index ↔ juego):** las dos páginas cargan el MISMO `js/app.js`, así que todo lo compartido debe ser IDÉNTICO en ambas: el **modal de checkout** (`#checkoutModal` — selector de envío `#coShip`, resumen `#coSubtotal`/`#coEnvioLine`/`#coTotal`, opciones de pago), el buscador y el carrito. Ya rompió por desincronizarse (el selector de envío quedó solo en index → los pedidos del catálogo caían a retiro/₡0). **Al tocar checkout/carrito/buscador, editar AMBAS y verificar en juego.html** (la gente compra desde el catálogo).
3. **Nombres de assets en minúscula-con-guion** (`magic.webp`, no `Magic.webp`): Vercel es Linux, sensible a mayúsculas; un mismatch da 404 en producción aunque funcione en Windows.
4. **Push solo con OK explícito del usuario** (dispara deploy a producción).
5. **No recrear arte/logos con copyright** — el usuario provee los archivos; yo los optimizo/cableo.
6. Commits terminan con `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.
7. **NUNCA borrar los tags de verificación/medición del `<head>`:** el meta `google-site-verification` de index.html (Google revalida; si se quita, se pierde la verificación de Search Console) ni el snippet `gtag.js` (GA `G-X6LMX9VR0Y`). Si hay que reordenar el `<head>`, conservarlos.
8. **REGLA DE ORO — toda carta abre su detalle CON descripción:** cualquier carta que se suba debe tener su ficha `/carta/<slug>.html` (click en el grid la abre) y mostrar la descripción/efecto + atributos como Riftbound. Al agregar cartas SIEMPRE correr `python make_cartas.py` y verificar el click-through. Para juegos sin CSV rico (One Piece) la data va en `onepiece_rich.json` (efecto/atributos, keyed por `img` url). ⚠️ Las cartas subidas por el **panel** NO generan ficha solas (el panel no corre Python) → tras un publish manual hay que hacer rebuild + push.
9. **REGLA — cartas nuevas = base + catálogo del panel + ficha + BUSCABLES.** Cada vez que se agreguen cartas (una expansión nueva, o lo que Andrés suba por el panel) tienen que quedar en los CUATRO lados: `productos.json` (base), `catalogo/<juego>.json` (panel, espejo por `img`), su ficha `/carta/`, y **encontrables** en la tienda. Flujo: `python make_catalogo.py <juego>` → agregar a `productos.json` a **stock 0** (Andrés sube el stock desde el panel según lo que tenga físico) → `python make_cartas.py`. **📘 Proceso completo paso a paso en [EXPANSIONES.md](EXPANSIONES.md)** (probado con Vendetta) — seguirlo cuando salga una expansión nueva.
   - **Visibilidad (decidida con Andrés 2026-07-24):** navegar el catálogo sin pedir nada muestra **solo lo comprable** (se conserva su regla de «stock 0 no aparece»); en cuanto el cliente **busca o filtra algo específico**, se ven TODAS con las agotadas marcadas «Agotado» → `userNarrowed()` en `js/app.js`. Los **conteos de los dropdowns siempre incluyen agotadas**, si no una expansión entera sin stock (ej. Vendetta) desaparecería del filtro. El buscador nunca las excluye (ordena disponibles primero + tag `.sr__out`).

## Convenciones técnicas
- **Imágenes externas (rgpub/Sanity CDN):** optimizar con `imgURL(url, w)` → agrega `&w=N&auto=format&q=78` (sirve webp chico). `auto=format` necesita header `Accept` de navegador.
- **`url()` dentro de `var()` en CSS** se resuelve relativo al `.css` (da `css/assets/...`). Para fondos por `--var` setear URL ABSOLUTA desde JS: `new URL(path, location.href).href`.
- **productos.json** se carga con `fetch('productos.json', {cache:'no-cache'})` (revalida ETag, no re-baja todo).
- **Imágenes lazy** (`loading="lazy"`) NO se disparan en el preview automatizado (quedan naturalWidth=0); para arte alto-en-página usar carga eager.
- **Widgets (`show_widget`)** no cargan imágenes de `http://localhost` (mixed-content) → verificar con screenshots del sitio real.

## Diseño
- Brutalist cálido vino/dorado. Tipografía 3 niveles auto-hospedada: `--font-display` Archivo Black (títulos/marca), `--font-body` Space Grotesk (UI), `--font-mono` Space Mono (precios/etiquetas). Vars: `--vino #6E1423 --dorado/--gold-bright --crema --negro --terracota`.
- Logos por juego sin caja blanca (`logoLight` transparente sobre fondo oscuro).

## Memoria extendida
Estado histórico detallado del proyecto en la memoria del usuario: `~/.claude/projects/.../memory/dado-de-oro-tienda.md`.
