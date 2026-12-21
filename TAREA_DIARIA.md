# Tarea diaria: edición de las 5 noticias de IA

Instrucciones para la tarea programada de Claude que corre todos los días a las 9:00 (Argentina).
Vos sos el editor: el script junta las noticias y calcula el score; vos evaluás y escribís en español.

## Pasos

1. Instalá dependencias: `pip install -q -r requirements.txt`
2. Juntá las candidatas: `python generar.py juntar`
   - Si dice `0 candidatas` (no se pudo leer ninguna fuente), **no publiques nada**: terminá
     informando el error y la salida del comando.
3. Leé `trabajo/instrucciones.txt` (criterios y formato) y `trabajo/candidatas.txt` (las noticias).
4. Escribí `trabajo/evaluaciones.json` con este formato, **una evaluación por cada id** de candidata:
   ```json
   {"evaluaciones": [
     {"id": 0, "importancia": 8, "es_ia": true, "duplicado_de": null,
      "titulo": "...", "resumen": "...", "descripcion": "..."}
   ]}
   ```
   - `importancia` 0-10 según los criterios de `instrucciones.txt`. Sé exigente: un 9-10 es raro.
   - Si dos candidatas cuentan la misma historia (aunque estén en idiomas distintos), marcá la de
     menor calidad con `duplicado_de` = id de la otra.
   - `titulo`, `resumen` y `descripcion` en español neutro, fieles al título y extracto. No inventes
     cifras, nombres ni detalles que no estén en el texto. Si el extracto está vacío, la descripción
     se limita a lo que dice el título, sin especular.
5. Publicá: `python generar.py publicar`. Si falla por el formato del JSON, corregilo y repetí.
6. Revisá con `git status` que solo cambiaron archivos en `docs/` y `datos/`. Luego:
   ```
   git add docs datos
   git commit -m "Edición AAAA-MM-DD"   (la fecha de hoy en Argentina)
   git push origin HEAD:main
   ```
   Si el push es rechazado porque `main` cambió, hacé `git pull --rebase origin main` y volvé a pushear.
   Publicar en `main` es lo que actualiza la página: no abras un pull request.

## No hagas

- No modifiques `generar.py`, `fuentes.py`, este archivo ni el workflow.
- No subas la carpeta `trabajo/` (está en `.gitignore`).

Al terminar, respondé con las 5 noticias publicadas (título y score) o con el error que impidió publicar.
