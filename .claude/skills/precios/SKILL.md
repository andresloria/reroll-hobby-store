---
name: precios
description: Revisa los precios de Riftbound y One Piece contra TCGplayer; aplica y publica solo cuando Andrés dice «actualiza». Solo cuando Andrés escribe /precios.
disable-model-invocation: true
---

## Revisar

1. `git status --short`: si `productos.json` o `data/stock.json` tienen cambios sin
   commitear, avisale a Andrés y pará.
2. `git pull --ff-only origin main`
3. `mkdir -p reportes/_tmp && rm -f reportes/_tmp/precios.json` — un resumen viejo
   nunca debe presentarse como de esta corrida.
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
