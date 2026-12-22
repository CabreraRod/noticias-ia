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
6. **Video de Lucía (cada 4 días).** Corré `python video.py preparar`.
   - Si dice `NO TOCA VIDEO`, seguí con el paso 7.
   - Si dice `TOCA VIDEO`, seguí la sección "Video de Lucía" de abajo y después volvé al paso 7.
     Si el video falla en cualquier punto, **no lo registres**: publicá igual las noticias (paso 7) e informá
     qué falló. Al no quedar registrado, la tarea de mañana lo vuelve a intentar.
7. Revisá con `git status` que solo cambiaron archivos en `docs/` y `datos/`. Luego:
   ```
   git add docs datos
   git commit -m "Edición AAAA-MM-DD"   (la fecha de hoy en Argentina)
   git push origin HEAD:main
   ```
   Si el push es rechazado porque `main` cambió, hacé `git pull --rebase origin main` y volvé a pushear.
   Publicar en `main` es lo que actualiza la página: no abras un pull request.

## Video de Lucía

Lucía es la presentadora (generada con IA) del sitio. Cada 4 días cuenta en un video vertical de ~1 minuto
las 4 noticias de mayor score de los últimos 4 días. Se hace con el conector **higgsfield**: 2 tomas de
30 s con el modelo Muse (1 crédito por segundo, **60 créditos por video**) que después se unen.

**Tope de gasto:** como máximo 4 generaciones de video por día (120 créditos). Nunca uses otro modelo,
otra duración ni lipsync, y no generes imágenes ni audios.

1. Leé `trabajo/video.json` (las 4 noticias, ya ordenadas por score).
2. Escribí `trabajo/guion.json` en español neutro, con lo que Lucía va a decir:
   ```json
   {"parte1": "Hola, hola, soy Lucía y esto es IA del día, el resumen de los últimos días. Número uno: ... Número dos: ...",
    "parte2": "Número tres: ... Número cuatro: ... Eso es todo. Todas las noticias están en la página. ¡Nos vemos en unos días!"}
   ```
   - Cada parte dura 30 s: **entre 50 y 68 palabras** (la mejor medida es ~60). Unas 25 palabras por noticia:
     qué pasó y por qué importa, en frases cortas y fáciles de decir.
   - Fiel al título y resumen de cada noticia: no inventes datos.
   - Números con letras ("cinco punto seis", "dos mil millones") y sin comillas dobles.
3. Corré `python video.py prompts`. Si marca errores, corregí el guion y repetí.
4. Con la herramienta `balance` de higgsfield, revisá los créditos. Si hay menos de 65, no generes el video
   e informá que hay que recargar créditos.
5. Generá las 2 tomas con `generate_video` (pueden ir a la vez), usando `trabajo/prompts.json`:
   - `model`: `muse_video_2_0`, `aspect_ratio`: `9:16`, `duration`: `30`
   - `medias`: `[{"value": <imagen de prompts.json>, "role": "image_references"}]`
   - `prompt`: el texto de `parte1` (y `parte2` en la otra toma), **exacto, sin cambios**.

   Esperá a que terminen con `jobs_wait`. Si una toma termina en `failed` o `nsfw` (esas no se cobran),
   repetila una sola vez con los mismos datos.
6. Uní las tomas en el sandbox de higgsfield (`sandbox_exec`). Usá `background: true`, porque la
   transcripción tarda más de un minuto, y después consultá el log hasta que termine:
   ```bash
   mkdir -p lucia && cd lucia && rm -f *.mp4 *.jpg \
   && curl -fsSL -o armar_video.py https://raw.githubusercontent.com/CabreraRod/noticias-ia/main/herramientas/armar_video.py \
   && cat > guion.json <<'EOF'
   <el contenido de trabajo/guion.json>
   EOF
   python3 armar_video.py '<url resultado parte1>' '<url resultado parte2>' guion.json
   ```
   Revisá el informe que imprime y mirá los cuadros (`image_paths`: `lucia/f1.jpg` a `lucia/f4.jpg`):
   - `guion_dicho_pct` tiene que ser 80 o más en las dos partes. Si una parte no llega, regenerala una vez
     (sin pasar el tope de 4 generaciones) y repetí este paso.
   - En los cuadros tiene que verse la misma mujer rubia de pelo corto, con el look rave verde y negro.
7. Subí `lucia/resumen.mp4`:
   - Llamá a `media_upload` con `filename` `lucia-AAAA-MM-DD.mp4` y `content_type` `video/mp4`.
   - Hacé el PUT desde el sandbox: `curl -sf -X PUT -H 'Content-Type: video/mp4' --upload-file lucia/resumen.mp4 '<upload_url>'`.
   - Confirmá con `media_confirm` (`type`: `video`). La respuesta trae la `url` pública.
8. Traé el video al repo y registralo (AAAA-MM-DD es la fecha de `trabajo/video.json`):
   ```
   mkdir -p docs/videos && curl -fsSL -o docs/videos/AAAA-MM-DD.mp4 '<url de media_confirm>'
   python video.py registrar videos/AAAA-MM-DD.mp4
   ```
   Si la descarga falla, por ejemplo porque la red no lo permite, registrá la URL directamente:
   `python video.py registrar '<url de media_confirm>'`.
9. Volvé a correr `python generar.py publicar`: así la portada muestra el video nuevo.

## No hagas

- No modifiques `generar.py`, `video.py`, `fuentes.py`, `herramientas/`, este archivo ni el workflow.
- No subas la carpeta `trabajo/` (está en `.gitignore`).

Al terminar, respondé con las 5 noticias publicadas (título y score) o con el error que impidió publicar.
Si hoy tocaba video, agregá también si se publicó, cuántos créditos gastó y cuántos quedan.
