---
name: salud
description: Revisa que Reroll Hobby Store esté sana en producción. Solo cuando Andrés escribe /salud.
disable-model-invocation: true
---

1. `git fetch origin` — solo actualiza las referencias; no toca los archivos.
2. `mkdir -p reportes/_tmp && rm -f reportes/_tmp/salud.json` — un resultado viejo
   nunca debe presentarse como de esta corrida.
3. Lanzá el subagente `agente-salud` (herramienta Agent, `subagent_type: "agente-salud"`,
   `run_in_background: false`) con el prompt:
   «Revisá la salud de la tienda. El repo ya está actualizado con git fetch; no corras git.»
4. Mostrale a Andrés lo que devolvió. No arregles nada sin su OK.
