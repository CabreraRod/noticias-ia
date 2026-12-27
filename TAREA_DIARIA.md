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
     {"id": 0, "importancia": 8, "es_ia": true, "duplicado_de": null, "repetida": false,
      "titulo": "...", "resumen": "...", "descripcion": "..."}
   ]}
   ```
   - `importancia` 0-10 según los criterios de `instrucciones.txt`. Sé exigente: un 9-10 es raro.
   - Si dos candidatas cuentan la misma historia (aunque estén en idiomas distintos), marcá la de
     menor calidad con `duplicado_de` = id de la otra.
   - `candidatas.txt` empieza con lo que ya se publicó los 3 días anteriores, y marca con ⚠ las candidatas
     parecidas. Poné `repetida: true` si la historia ya salió y no trae un desarrollo nuevo importante
     (otra nota sobre el mismo discurso o anuncio es repetida). Si hay un desarrollo nuevo, `repetida: false`
     y el título cuenta ese desarrollo.
   - La `descripcion` no repite el resumen con otras palabras: suma contexto y por qué importa.
   - `titulo`, `resumen` y `descripcion` en español neutro, fieles al título y extracto. No inventes
     cifras, nombres ni detalles que no estén en el texto. Si el extracto está vacío, la descripción
     se limita a lo que dice el título, sin especular.
5. Publicá: `python generar.py publicar`. Si falla por el formato del JSON, corregilo y repetí.
6. **Video de Lucía (los lunes).** Corré `python video.py preparar`.
   - Si dice `NO TOCA VIDEO`, seguí con el paso 7.
   - Si dice `TOCA VIDEO`, seguí la sección "Video de Lucía" de abajo y después volvé al paso 7.
     Si el video falla en cualquier punto, **no lo registres**: publicá igual las noticias (paso 7) e informá
     qué falló. Al no quedar registrado, no se reintenta hasta el lunes siguiente (para no gastar créditos todos los días).
7. Revisá con `git status` que solo cambiaron archivos en `docs/` y `datos/`. Luego:
   ```
   git add docs datos
   git commit -m "Edición AAAA-MM-DD"   (la fecha de hoy en Argentina)
   git push origin HEAD:main
   ```
   Si el push es rechazado porque `main` cambió, hacé `git pull --rebase origin main` y volvé a pushear.
   Publicar en `main` es lo que actualiza la página: no abras un pull request.
8. **Carrusel para Instagram y Facebook.** Seguí la sección "Carrusel del día" de abajo. Si falla, la
   edición ya quedó publicada: informá qué falló y no reintentes más de una vez.
9. **Newsletter por mail.** Corré `python newsletter.py publicar`.
   - `SIN CLAVE` o `YA ENVIADA` no son errores: seguí.
   - Si dice que la creó, subí el registro: `git add datos/newsletter && git commit -m "Newsletter AAAA-MM-DD" && git push origin HEAD:main`.
   - Si Buttondown responde un error, informalo y no reintentes (así nadie recibe el mail dos veces).

## Video de Lucía

Lucía es la presentadora (generada con IA) del sitio. Los lunes cuenta en un video vertical de ~1 minuto
las 5 noticias de mayor score de la semana pasada (lunes a domingo). Se hace con el conector **higgsfield**: 2 tomas de
30 s con el modelo Muse (1 crédito por segundo, **60 créditos por video**) que después se unen.

**Tope de gasto:** como máximo 4 generaciones de video por día (120 créditos). Nunca uses otro modelo,
otra duración ni lipsync, y en esta sección no generes imágenes ni audios.

1. Leé `trabajo/video.json` (las 5 noticias, ya ordenadas por score).
2. Escribí `trabajo/guion.json` en español neutro, con lo que Lucía va a decir:
   ```json
   {"parte1": "Hola, hola, soy Lucía y esto es IA del día, el resumen de la semana. Número uno: ... Número dos: ... Número tres: ...",
    "parte2": "Número cuatro: ... Número cinco: ... Eso es todo. Todas las noticias están en la página. ¡Nos vemos el lunes que viene!"}
   ```
   - Cada parte dura 30 s: **entre 50 y 68 palabras** (la mejor medida es ~60). Unas 20 palabras por noticia (3 en la parte 1, 2 en la parte 2):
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

## Carrusel del día

Todos los días se arma un carrusel de 7 imágenes de 1080x1350 (portada con Lucía, una imagen por cada
noticia y cierre) más el texto de la publicación. Queda en `docs/carrusel/AAAA-MM-DD/`, desde donde se
publica en Instagram y Facebook. Solo la noticia 1 lleva una ilustración hecha con IA: **1 crédito por
día**, como máximo 2 intentos.

1. **Ilustración de la noticia 1.** Con `generate_image` de higgsfield: `model` `auto`, `use_case`
   `illustration`, `aspect_ratio` `16:9`, `count` 1. El `prompt` va en inglés: describí con una escena
   visual y simbólica de qué trata la noticia 1 de hoy y terminá con este texto exacto:
   `Editorial illustration, cinematic, moody, black background with neon green (#22e36b) light accents, high contrast, minimal, no text, no letters, no logos, no real people.`
   No muestres personas reales ni marcas. Esperá con `jobs_wait` y guardá la `result_url`. Si falla
   dos veces, seguí sin ilustración (en el paso 2 usá `-` en lugar de la URL).
2. **Armar las imágenes** en el sandbox de higgsfield (`sandbox_exec`, `timeout_seconds` 120):
   ```bash
   curl -fsSL https://raw.githubusercontent.com/CabreraRod/noticias-ia/main/herramientas/armar_carrusel.sh | bash -s AAAA-MM-DD '<result_url o ->'
   ```
   Mirá la vista previa (`image_paths`: `carrusel/vista.jpg`): no tiene que haber texto cortado ni encimado.
3. **Traerlas al repo:**
   - Llamá a `media_upload` con `filename` `carrusel-AAAA-MM-DD.zip`.
   - Hacé el PUT desde el sandbox: `curl -sf -X PUT -H 'Content-Type: <content_type>' --upload-file carrusel/AAAA-MM-DD.zip '<upload_url>'`.
   - Confirmalo con `media_confirm` (`type` `file`).
   - Descargá el zip con la `url` y descomprimilo en `docs/carrusel/AAAA-MM-DD/`:
     ```
     curl -fsSL -o /tmp/carrusel.zip '<url>'
     python -c "import zipfile,sys; zipfile.ZipFile('/tmp/carrusel.zip').extractall(sys.argv[1])" docs/carrusel/AAAA-MM-DD
     ```
4. Subilo: `git add docs/carrusel && git commit -m "Carrusel AAAA-MM-DD" && git push origin HEAD:main`.

## No hagas

- No modifiques `generar.py`, `video.py`, `newsletter.py`, `fuentes.py`, `herramientas/`, `tests/`, este archivo ni el workflow.
- No subas la carpeta `trabajo/` (está en `.gitignore`).

Al terminar, respondé con las 5 noticias publicadas (título y score) o con el error que impidió publicar.
Si hoy tocaba video, agregá también si se publicó. Informá si el carrusel quedó listo, qué pasó con la newsletter, los créditos gastados y cuántos quedan.
