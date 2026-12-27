# IA del día

Las **5 noticias más importantes de inteligencia artificial de cada día, en español**, elegidas por un
score transparente y publicadas a las 9:00 (Argentina). Cada lunes, Lucía (presentadora generada con IA)
las resume en video, y cada día sale un carrusel para Instagram y Facebook.

- Sitio: https://iadeldia.vercel.app · RSS: https://iadeldia.vercel.app/feed.xml
- Redes: [Instagram @ia.deldia](https://www.instagram.com/ia.deldia/) · [Facebook](https://www.facebook.com/profile.php?id=61597825924237)
- Respaldo: https://cabrerarod.github.io/noticias-ia/ (GitHub Pages, misma carpeta `docs/`)

## Cómo funciona

Una **tarea programada de Claude** en la nube (9:00 Argentina, sin API key) sigue
[TAREA_DIARIA.md](TAREA_DIARIA.md), que es el contrato operativo:

1. `python generar.py juntar` lee los feeds de [fuentes.py](fuentes.py) (últimas 30 h), agrupa artículos de
   la misma historia y deja las 25 mejores candidatas en `trabajo/` junto con lo publicado los 3 días anteriores.
2. Claude, como editor, escribe `trabajo/evaluaciones.json`: importancia 0-10, duplicados, si la historia
   ya salió (`repetida`) y título/resumen/descripción en español.
3. `python generar.py publicar` calcula el score, guarda `datos/AAAA-MM-DD.json` y genera `docs/`
   (portada, archivo, `feed.xml`, `sitemap.xml`). El push a `main` publica en Vercel.
4. Los lunes, `video.py` arma el video semanal de Lucía (Higgsfield: Muse + sandbox).
5. Todos los días, `herramientas/` arma el carrusel de 7 imágenes en `docs/carrusel/AAAA-MM-DD/`.
   Por ahora se publica a mano desde Meta Business Suite.
6. `python newsletter.py publicar` manda las 5 noticias por mail con Buttondown (ver "Newsletter").

## Reglas editoriales

- **Score (0-100)** = 50% importancia (editor) + 25% cobertura + 15% reputación de la fuente + 10% recencia
  (`PESOS` en `generar.py`).
- **Cobertura ponderada**: cada medio distinto suma su peso de reputación (`PESO_MEDIOS`, 0.5 si es
  desconocido); 10 repetidoras locales no valen más que tres agencias grandes.
- **Sin repeticiones**: una historia publicada en los últimos 3 días solo vuelve si trae un desarrollo
  nuevo, y entonces el título cuenta ese desarrollo. El script avisa los parecidos (`parecida_publicada`)
  y el mismo link nunca se publica dos veces.
- Fidelidad: nada que no esté en el título o el extracto. La descripción agrega contexto; no repite el resumen.

## Estructura

| Ruta | Qué es |
|---|---|
| `generar.py` | Feeds → historias → score → HTML, RSS y sitemap. Modos `juntar`, `publicar` y `auto` (con API key) |
| `newsletter.py` | Mail diario: arma el HTML y lo crea en Buttondown; registra cada envío en `datos/newsletter/` |
| `video.py` | Video semanal: qué noticias, validación del guion, prompts de Muse, registro |
| `fuentes.py` | Feeds RSS y pesos de reputación de los medios |
| `herramientas/` | Scripts que corren en el sandbox de Higgsfield: `armar_video.py`, `carrusel.py`, `render.js`, `armar_carrusel.sh` |
| `datos/` | Fuente de verdad: una edición por día (`AAAA-MM-DD.json`) y `videos/` |
| `docs/` | Sitio generado (no editar a mano, salvo `favicon.svg` y `og.jpg`) |
| `tests/` | Tests del generador |
| `personajes/`, `trabajo/` | Locales, fuera de git (imágenes de Lucía, archivos de trabajo de la tarea) |

## Desarrollo

```powershell
pip install -r requirements.txt
python -m unittest discover -s tests
python generar.py            # todo en un paso: con ANTHROPIC_API_KEY usa Claude; sin clave, solo fuentes en español
```

## Newsletter

Buttondown es gratis hasta 100 suscriptores e incluye la API. Para activarla:

1. Crear la cuenta en buttondown.com y copiar el usuario y la clave de la API (Settings → API).
2. Poner el usuario en `NEWSLETTER_USUARIO` (`generar.py`): la web muestra el formulario de suscripción.
3. En el entorno de la tarea (claude.ai/code → Default): variable `BUTTONDOWN_API_KEY` y dominio permitido
   `api.buttondown.com`.
4. Al principio cada mail queda como **borrador** en Buttondown. Cuando el formato esté bien, agregar
   `BUTTONDOWN_ESTADO=about_to_send` para que se envíe solo.

Vista previa sin enviar nada: `python newsletter.py vista` (escribe `trabajo/newsletter.html`).

## Costos y límites

- Tarea diaria: incluida en la suscripción de Claude. Hosting: Vercel Hobby y GitHub Pages, gratis.
- Higgsfield: video semanal ~60 créditos (tope 120 por día de video), carrusel 1 crédito por día.
- Buttondown: gratis hasta 100 suscriptores.
- El plan Hobby de Vercel es para uso no comercial: si el sitio se monetiza, conviene Cloudflare Pages o Vercel Pro.

## Pendiente

- Publicación automática en Instagram y Facebook con la API de Meta: falta la app de desarrollador y un token
  de usuario del sistema guardado como `META_TOKEN` en el entorno de la tarea.
- Activar la newsletter: crear la cuenta de Buttondown y cargar la clave (sección "Newsletter").
- Con más de 100 suscriptores, Buttondown cobra; Brevo es la alternativa gratis (300 mails por día).
