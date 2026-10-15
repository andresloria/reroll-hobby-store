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
4. `javascript_tool` corta las respuestas en ~1.000 caracteres y la caja pesa ~20.000,
   así que **no** la traigas por ahí. Calculá su huella y ponela en la página (esto
   cambia solo lo que se ve en esa pestaña; la caja no se toca):

   ```js
   var r = localStorage.getItem('reroll_sales') || '[]';
   var buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(r));
   document.body.innerHTML = '<main><pre id="caja"></pre></main>';
   document.getElementById('caja').textContent = 'INICIO_CAJA' + r + 'FIN_CAJA';
   Array.from(new Uint8Array(buf)).map(function(b){return b.toString(16).padStart(2,'0');}).join('') + ' ' + r.length
   ```
   Anotá la huella y el largo que devuelve.
5. `get_page_text` trae la página entera. Tomá lo que está entre `INICIO_CAJA` y
   `FIN_CAJA` y guardalo **tal cual** (herramienta Write, sin salto de línea al final)
   en `reportes/ventas-AAAA-MM-DD.json` (fecha de hoy). Verificá que la copia sea
   idéntica:
   `python -c "import hashlib,json;r=open('reportes/ventas-AAAA-MM-DD.json',encoding='utf-8',newline='').read();print(hashlib.sha256(r.encode('utf-8')).hexdigest(),len(r),len(json.loads(r)),'entradas')"`
   La huella tiene que ser la del paso 4. Si no coincide, borrá el archivo y repetí:
   un respaldo con un carácter mal es peor que ninguno.
6. Cerrá la pestaña con `tabs_close_mcp` (quedó con la vista cambiada).
7. Corré:
   - con caja: `python ventas.py reportes/ventas-AAAA-MM-DD.json --salida reportes/_tmp/ventas.json`
   - sin caja: `python ventas.py --solo-pedidos --salida reportes/_tmp/ventas.json`
8. Presentale a Andrés (leyendo `reportes/_tmp/ventas.json`): ingresos del mes contra el
   anterior, últimos 7 días, cantidad de ventas, ticket promedio, web contra directas,
   lo que más vendió, y los pedidos (pendientes, vencidos). Si no hubo caja, decilo
   claramente. Si `sin_anotar` no está vacío, listalo y **ofrecé** anotarlo.
9. **Solo si Andrés acepta anotar un pedido:**
   - **Antes de escribir, pedile que cierre toda pestaña del panel (`admin.html`) que
     tenga abierta, y esperá a que confirme.** Esa pestaña guarda su propia copia de
     la caja en memoria: la próxima vez que él anote o borre algo ahí, **pisaría lo que
     agregás** y repetiría los números de venta (y borrar una borraría las dos).
     `tabs_context_mcp` NO ve sus pestañas, solo las tuyas: hay que preguntarle.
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
   - Recargá tu pestaña y volvé a leer la cantidad de entradas, para confirmar que
     quedaron. Decile a Andrés cuántas entradas y cuánta plata se agregaron, y que
     **recién ahora** abra el panel. Cerrá la pestaña.
