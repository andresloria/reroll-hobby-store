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
