# IA del día

Página web que todos los días a las **9:00 (hora de Argentina)** publica las **5 noticias más
importantes de inteligencia artificial**, en español, cada una con un resumen, una descripción
y el link a la nota original.

**Sitio:** https://iadeldia.vercel.app (Vercel publica la carpeta `docs/` en cada push a `main`;
GitHub Pages sigue como respaldo en https://cabrerarod.github.io/noticias-ia/).

## Cómo se elige el top 5

1. Se leen los feeds RSS de [fuentes.py](fuentes.py) (últimas 30 horas).
2. Se agrupan los artículos que cuentan la misma historia.
3. Claude (`claude-opus-5-5`) evalúa la importancia de las 25 mejores candidatas, descarta duplicados
   y lo que no es IA, y escribe título, resumen y descripción en español.
4. **Score (0-100)** = 50% importancia + 25% cobertura (cuántos medios la publican)
   + 15% reputación de la fuente + 10% recencia. Los pesos están en `PESOS` en [generar.py](generar.py).

## Publicación automática

Una **tarea programada de Claude** en la nube corre todos los días a las 9:00 (Argentina), usa tu
suscripción de Claude (sin API key) y sigue [TAREA_DIARIA.md](TAREA_DIARIA.md):

1. `python generar.py juntar` lee las fuentes y deja las 25 candidatas en `trabajo/`.
2. Claude escribe `trabajo/evaluaciones.json` (importancia, duplicados, título/resumen/descripción en español).
3. `python generar.py publicar` calcula el score final y genera `docs/`.
4. Hace commit y push a `main`; GitHub Pages publica la página.

Las tareas se administran en https://claude.ai/code/routines.

Respaldo: `python generar.py` (sin argumentos) hace todo en un paso. Con `ANTHROPIC_API_KEY` usa la
API; sin clave, publica solo noticias de medios en español y sin resúmenes.

## Probar en tu compu

```powershell
pip install -r requirements.txt
python generar.py
```

Sin `ANTHROPIC_API_KEY` también funciona, pero publica los títulos originales sin traducir ni resumir.

## Video de Lucía (cada 4 días)

La misma tarea de las 9 corre `python video.py preparar`. Cada 4 días elige las 4 noticias de mayor
score de los últimos 4 días (sin repetir historias) y Lucía, la presentadora generada con IA, las
cuenta en un video vertical de ~1 minuto que aparece arriba en la portada.

- Se hace con el conector de Higgsfield: 2 tomas de 30 s con Muse (60 créditos por video).
- `herramientas/armar_video.py` corre en el sandbox de Higgsfield: corta lo que Muse improvisa
  al final de cada toma, une las tomas y comprime el video (~8 MB).
- Los videos quedan en `docs/videos/` y su registro (noticias y guion) en `datos/videos/`.
- Pasos detallados y tope de gasto: sección "Video de Lucía" de `TAREA_DIARIA.md`.
