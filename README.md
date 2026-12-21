# IA del día

Página web que todos los días a las **9:00 (hora de Argentina)** publica las **5 noticias más
importantes de inteligencia artificial**, en español, cada una con un resumen, una descripción
y el link a la nota original.

## Cómo se elige el top 5

1. Se leen los feeds RSS de [fuentes.py](fuentes.py) (últimas 30 horas).
2. Se agrupan los artículos que cuentan la misma historia.
3. Claude (`claude-opus-5-5`) evalúa la importancia de las 25 mejores candidatas, descarta duplicados
   y lo que no es IA, y escribe título, resumen y descripción en español.
4. **Score (0-100)** = 50% importancia + 25% cobertura (cuántos medios la publican)
   + 15% reputación de la fuente + 10% recencia. Los pesos están en `PESOS` en [generar.py](generar.py).

## Publicación automática (GitHub Actions + GitHub Pages)

1. Subí esta carpeta a un repositorio de GitHub.
2. En el repo: **Settings → Secrets and variables → Actions → New repository secret**
   con el nombre `ANTHROPIC_API_KEY` y tu API key de https://platform.claude.com.
3. **Settings → Pages**: Source = *Deploy from a branch*, branch `main`, carpeta `/docs`.
4. **Actions → Edición diaria → Run workflow** para publicar la primera edición.

Desde ahí corre solo todos los días a las 12:00 UTC (9:00 en Argentina). GitHub puede demorarlo unos minutos.

## Probar en tu compu

```powershell
pip install -r requirements.txt
python generar.py
```

Sin `ANTHROPIC_API_KEY` también funciona, pero publica los títulos originales sin traducir ni resumir.
