"""Genera la edición diaria: las 5 noticias de IA más importantes, en español.

Pasos:
  1. Lee los feeds RSS de fuentes.py (últimas 30 horas).
  2. Agrupa artículos que cuentan la misma historia (por similitud de títulos).
  3. Calcula un score preliminar (cobertura, fuente, recencia) y elige ~25 candidatas.
  4. Claude evalúa la importancia de cada candidata y escribe título, resumen y
     descripción en español.
  5. Score final = 50% importancia (Claude) + 25% cobertura + 15% fuente + 10% recencia.
  6. Publica docs/index.html, docs/archivo/AAAA-MM-DD.html y datos/AAAA-MM-DD.json.

Uso:  python generar.py            (necesita ANTHROPIC_API_KEY para resumir en español)
"""

from __future__ import annotations

import html
import json
import math
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import feedparser
from pydantic import BaseModel, Field

from fuentes import FUENTES, PESO_MEDIOS

RAIZ = Path(__file__).parent
DOCS = RAIZ / "docs"
DATOS = RAIZ / "datos"
SITIO = "https://iadeldia.vercel.app"
INSTAGRAM = "https://www.instagram.com/ia.deldia/"
FACEBOOK = "https://www.facebook.com/profile.php?id=61597825924237"
NEWSLETTER_USUARIO = ""  # usuario de Buttondown; vacío = la web no muestra el formulario de suscripción
ZONA = ZoneInfo(os.environ.get("ZONA_HORARIA", "America/Argentina/Buenos_Aires"))
VENTANA_HORAS = 30
CANDIDATAS = 25
TOP = 5
MEMORIA_DIAS = 3          # días hacia atrás para no repetir historias ya publicadas
SIM_YA_PUBLICADA = 0.4    # parecido de títulos a partir del cual se avisa al editor
COBERTURA_PLENA = 5.0     # suma de pesos de medios distintos que da cobertura 100
PESO_DESCONOCIDO = 0.5    # peso de un medio que no está en PESO_MEDIOS
MODELO = "claude-opus-5-5"

PESOS = {"importancia": 0.50, "cobertura": 0.25, "fuente": 0.15, "recencia": 0.10}

STOPWORDS = set(
    """a an the of to in on for and or with by from at is are was be as its it this that new
    how why what will can says say after over into about more than his her their your our
    el la los las de del y o en un una por para con que se su sus al es lo como más sobre ya""".split()
)


# --------------------------------------------------------------------------- RSS

@dataclass
class Articulo:
    titulo: str
    link: str
    medio: str
    peso_medio: float
    fecha: datetime
    extracto: str
    via_agregador: bool
    idioma: str


@dataclass
class Historia:
    articulos: list[Articulo] = field(default_factory=list)
    tokens: set[str] = field(default_factory=set)

    @property
    def principal(self) -> Articulo:
        # Preferimos el link directo al medio (no el redirect de Google News) y el medio de más peso.
        return max(self.articulos, key=lambda a: (not a.via_agregador, a.peso_medio, len(a.extracto)))

    @property
    def medios(self) -> list[str]:
        vistos: dict[str, None] = {}
        for a in sorted(self.articulos, key=lambda a: -a.peso_medio):
            vistos.setdefault(a.medio, None)
        return list(vistos)


def limpiar_html(texto: str) -> str:
    texto = re.sub(r"<[^>]+>", " ", texto or "")
    return re.sub(r"\s+", " ", html.unescape(texto)).strip()


def tokens_de(titulo: str) -> set[str]:
    t = unicodedata.normalize("NFKD", titulo.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return {w for w in re.findall(r"[a-z0-9]+", t) if len(w) > 2 and w not in STOPWORDS}


def leer_feeds(ahora: datetime) -> list[Articulo]:
    limite = ahora - timedelta(hours=VENTANA_HORAS)
    articulos: list[Articulo] = []
    for nombre, url, peso, idioma in FUENTES:
        try:
            feed = feedparser.parse(url, agent="NoticiasIA/1.0 (+rss reader)")
        except Exception as e:  # noqa: BLE001
            print(f"  ! {nombre}: {e}", file=sys.stderr)
            continue
        n = 0
        es_agregador = "news.google.com" in url
        for e in feed.entries:
            fecha_t = e.get("published_parsed") or e.get("updated_parsed")
            if not fecha_t:
                continue
            fecha = datetime(*fecha_t[:6], tzinfo=timezone.utc)
            if fecha < limite or fecha > ahora + timedelta(hours=1):
                continue
            titulo = limpiar_html(e.get("title", ""))
            medio, peso_art = nombre, peso
            if es_agregador:
                fuente = e.get("source", {}) or {}
                medio = fuente.get("title") or nombre
                # Google News agrega " - Medio" al final del título.
                if titulo.endswith(" - " + medio):
                    titulo = titulo[: -len(" - " + medio)]
                peso_art = PESO_MEDIOS.get(medio.lower(), 0.5)
            if not titulo or not e.get("link"):
                continue
            articulos.append(Articulo(
                titulo=titulo,
                link=e.link,
                medio=medio,
                peso_medio=peso_art,
                fecha=fecha,
                extracto=limpiar_html(e.get("summary", ""))[:600],
                via_agregador=es_agregador,
                idioma=idioma,
            ))
            n += 1
        print(f"  {nombre}: {n} artículos")
    return articulos


def agrupar(articulos: list[Articulo]) -> list[Historia]:
    historias: list[Historia] = []
    for a in sorted(articulos, key=lambda a: -a.peso_medio):
        tk = tokens_de(a.titulo)
        mejor, sim_mejor = None, 0.0
        for h in historias:
            inter = len(tk & h.tokens)
            if inter < 2:
                continue
            sim = inter / min(len(tk), len(h.tokens) or 1)
            if sim > sim_mejor:
                mejor, sim_mejor = h, sim
        if mejor and sim_mejor >= 0.5:
            mejor.articulos.append(a)
            mejor.tokens |= tk
        else:
            historias.append(Historia([a], set(tk)))
    return historias


# --------------------------------------------------------------------------- score

def componentes(h: Historia, ahora: datetime) -> dict[str, float]:
    # Cobertura ponderada: cada medio distinto suma su peso de reputación, así diez repetidoras locales
    # no valen más que Reuters + Bloomberg + The Verge.
    pesos: dict[str, float] = {}
    for a in h.articulos:
        pesos[a.medio] = max(pesos.get(a.medio, 0.0), a.peso_medio)
    cobertura = min(1.0, math.log1p(sum(pesos.values())) / math.log1p(COBERTURA_PLENA))
    fuente = max(a.peso_medio for a in h.articulos)
    horas = (ahora - max(a.fecha for a in h.articulos)).total_seconds() / 3600
    recencia = max(0.0, 1 - horas / VENTANA_HORAS)
    return {"cobertura": cobertura, "fuente": fuente, "recencia": recencia}


def score_final(c: dict[str, float]) -> float:
    return round(100 * sum(PESOS[k] * c[k] for k in PESOS), 1)


# --------------------------------------------------------------------------- Claude

class Evaluacion(BaseModel):
    id: int = Field(description="El id de la historia candidata")
    importancia: int = Field(description="0 a 10: impacto real de la noticia en el mundo de la IA")
    es_ia: bool = Field(description="true si la noticia trata realmente sobre inteligencia artificial")
    duplicado_de: int | None = Field(description="id de otra candidata que cuenta la misma historia, o null")
    repetida: bool = Field(default=False, description=(
        "true si la historia ya se publicó en ediciones anteriores y no hay un desarrollo nuevo importante"))
    titulo: str = Field(description="Título en español, claro y sin clickbait (máx. 90 caracteres)")
    resumen: str = Field(description="Una oración en español con lo esencial (máx. 160 caracteres)")
    descripcion: str = Field(description="1 a 3 oraciones en español con contexto y por qué importa; no repite el resumen")


class Evaluaciones(BaseModel):
    evaluaciones: list[Evaluacion]


INSTRUCCIONES = """Sos el editor de un boletín diario en español sobre inteligencia artificial.
Te paso historias candidatas de las últimas 30 horas (título, medios que la cubren, extracto).

Para CADA candidata devolvé una evaluación:
- importancia (0-10): 9-10 = hito para la industria (modelo de frontera nuevo, regulación \
importante, adquisición o inversión enorme, avance científico); 6-8 = relevante para quien sigue \
la IA; 3-5 = de nicho; 0-2 = poco relevante, promocional, opinión o tutorial.
- es_ia: false si la noticia no trata realmente de IA.
- duplicado_de: si dos candidatas cuentan la misma historia, marcá la de menor calidad con el id de la otra.
- repetida: true si la historia ya salió en las ediciones anteriores (te paso la lista) y no trae un \
desarrollo nuevo importante (una votación, un lanzamiento, una cifra nueva). Otra nota sobre el mismo \
discurso, anuncio o declaración es repetida. Si hay un desarrollo nuevo, repetida = false y el título \
tiene que contar ese desarrollo, no la historia de fondo.
- titulo, resumen y descripcion en español neutro, fieles al extracto: no inventes datos que no estén ahí.
- El resumen dice qué pasó en una oración. La descripcion NO repite el resumen con otras palabras: suma \
contexto (quiénes, qué cambia, por qué importa). Si el extracto no da para más, que sea una sola oración breve.
"""


def recientes(ahora: datetime, dias: int = MEMORIA_DIAS) -> list[dict]:
    """Noticias publicadas en las ediciones de los `dias` anteriores (no incluye la de hoy)."""
    hoy = ahora.astimezone(ZONA).date()
    notas = []
    for i in range(1, dias + 1):
        clave = (hoy - timedelta(days=i)).isoformat()
        ruta = DATOS / f"{clave}.json"
        if ruta.exists():
            for n in json.loads(ruta.read_text(encoding="utf-8")):
                notas.append({"fecha": clave, "titulo": n["titulo"], "titulo_original": n.get("titulo_original", ""),
                              "link": n["link"]})
    return notas


GENERICOS = {"artificial", "intelligence", "inteligencia", "says", "dice", "new", "nuevo", "nueva"}


def parecido(a: str, b: str) -> float:
    """Palabras distintivas en común / palabras del título más corto (tolera paráfrasis)."""
    ta, tb = tokens_de(a) - GENERICOS, tokens_de(b) - GENERICOS
    comunes = ta & tb
    if len(comunes) < 2 or not ta or not tb:
        return 0.0
    return len(comunes) / min(len(ta), len(tb))


def parecida_publicada(cand: dict, publicadas: list[dict]) -> dict | None:
    """La noticia ya publicada más parecida a la candidata, si supera SIM_YA_PUBLICADA."""
    mejor, sim_mejor = None, 0.0
    for n in publicadas:
        if n["link"] == cand["link"]:
            return {**n, "similitud": 1.0}
        for titulo in (n["titulo_original"], n["titulo"]):
            sim = min(0.99, parecido(cand["titulo_original"], titulo))
            if sim > sim_mejor:
                mejor, sim_mejor = n, sim
    return {**mejor, "similitud": round(sim_mejor, 2)} if mejor and sim_mejor >= SIM_YA_PUBLICADA else None


def hay_claude() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def texto_candidatas(cands: list[dict], publicadas: list[dict] | None = None) -> str:
    """Lista de candidatas tal como se le pasa a Claude, precedida por lo ya publicado."""
    partes = []
    if publicadas:
        partes.append("YA PUBLICADAS en ediciones anteriores (no las repitas sin un desarrollo nuevo):\n"
                      + "\n".join(f"  - {n['fecha']}: {n['titulo']}" for n in publicadas))
        partes.append("CANDIDATAS DE HOY:")
    for c in cands:
        aviso = ""
        if c.get("parecida_a"):
            p = c["parecida_a"]
            aviso = f"\n    ⚠ Se parece a lo publicado el {p['fecha']}: «{p['titulo']}»"
        partes.append(f"[{c['id']}] {c['titulo_original']}\n    Medios ({len(c['medios'])}): {', '.join(c['medios'][:8])}\n"
                      f"    Extracto: {c['extracto'] or '(sin extracto)'}{aviso}")
    return "\n\n".join(partes)


def evaluar_con_claude(cands: list[dict]) -> dict[int, Evaluacion] | None:
    """Modo API: requiere ANTHROPIC_API_KEY. (El modo sin clave usa `juntar` + `publicar`.)"""
    if not hay_claude():
        return None
    import anthropic

    client = anthropic.Anthropic()
    try:
        resp = client.messages.parse(
            model=MODELO,
            max_tokens=16000,
            output_config={"effort": "medium"},
            system=INSTRUCCIONES,
            messages=[{"role": "user", "content": texto_candidatas(cands, recientes(datetime.now(timezone.utc)))}],
            output_format=Evaluaciones,
        )
    except anthropic.APIError as e:
        print(f"  ! Error de la API de Claude: {e}", file=sys.stderr)
        return None
    if resp.stop_reason != "end_turn" or resp.parsed_output is None:
        print(f"  ! Claude no completó la evaluación (stop_reason={resp.stop_reason}).", file=sys.stderr)
        return None
    return {ev.id: ev for ev in resp.parsed_output.evaluaciones}


# --------------------------------------------------------------------------- selección

def seleccionar(ahora: datetime, solo_espanol: bool) -> list[dict]:
    """Lee los feeds, agrupa y devuelve las candidatas con su score preliminar."""
    print("Leyendo feeds…")
    articulos = leer_feeds(ahora)
    if solo_espanol:
        # Sin Claude no se puede traducir: se usan solo los medios que publican en español.
        print("  ! Sin Claude: se usan solo fuentes en español, sin evaluar importancia.", file=sys.stderr)
        articulos = [a for a in articulos if a.idioma == "es"]
    historias = agrupar(articulos)
    print(f"{len(articulos)} artículos → {len(historias)} historias")

    def preliminar(h: Historia) -> float:  # importancia neutra hasta que opine Claude
        return score_final({**componentes(h, ahora), "importancia": 0.5})

    publicadas = recientes(ahora)
    cands = []
    for i, h in enumerate(sorted(historias, key=preliminar, reverse=True)[:CANDIDATAS]):
        p = h.principal
        cands.append({
            "id": i,
            "componentes": componentes(h, ahora),
            "titulo_original": p.titulo,
            "extracto": "" if p.extracto.startswith(p.titulo[:40]) else p.extracto,
            "medio": p.medio,
            "link": p.link,
            "medios": h.medios,
            "fecha": p.fecha.isoformat(),
        })
        cands[-1]["parecida_a"] = parecida_publicada(cands[-1], publicadas)
    return cands


def armar(cands: list[dict], evals: dict[int, Evaluacion] | None) -> list[dict]:
    """Combina candidatas + evaluaciones de Claude y devuelve el top del día."""
    resultado = []
    for cand in cands:
        c = dict(cand["componentes"])
        ev = evals.get(cand["id"]) if evals else None
        parecida = cand.get("parecida_a") or {}
        # Red de seguridad: el mismo link ya publicado nunca vuelve; sin editor, tampoco lo muy parecido.
        if parecida.get("similitud", 0) >= 1.0 or (evals is None and parecida.get("similitud", 0) >= 0.5):
            continue
        if evals is not None:
            if ev is None or not ev.es_ia or ev.duplicado_de is not None or ev.repetida:
                continue
            c["importancia"] = max(0, min(10, ev.importancia)) / 10
        else:
            c["importancia"] = 0.5
        resultado.append({
            "score": score_final(c),
            "componentes": {k: round(v * 100) for k, v in c.items()},
            "titulo": ev.titulo if ev else cand["titulo_original"],
            "resumen": ev.resumen if ev else cand["extracto"][:160],
            "descripcion": ev.descripcion if ev else cand["extracto"],
            "medio": cand["medio"],
            "link": cand["link"],
            "otros_medios": [m for m in cand["medios"] if m != cand["medio"]][:6],
            "fecha": cand["fecha"],
            "titulo_original": cand["titulo_original"],
        })
    resultado.sort(key=lambda r: r["score"], reverse=True)
    return resultado[:TOP]


# --------------------------------------------------------------------------- HTML

MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
DIAS = "lunes martes miércoles jueves viernes sábado domingo".split()


def fecha_larga(d: datetime) -> str:
    return f"{DIAS[d.weekday()].capitalize()} {d.day} de {MESES[d.month - 1]} de {d.year}"


def hace(fecha_iso: str, ahora: datetime) -> str:
    """'hace 5 h' / 'hace 2 días' para la fecha de una nota."""
    try:
        horas = (ahora - datetime.fromisoformat(fecha_iso)).total_seconds() / 3600
    except ValueError:
        return ""
    if horas < 1:
        return "hace menos de 1 h"
    return f"hace {horas:.0f} h" if horas < 36 else f"hace {horas / 24:.0f} días"


def bloque_suscripcion() -> str:
    if not NEWSLETTER_USUARIO:
        return ""
    return f"""
  <form class="suscribir" action="https://buttondown.com/api/emails/embed-subscribe/{NEWSLETTER_USUARIO}" method="post" target="_blank">
    <label for="mail"><strong>Recibilas por mail</strong> cada mañana, gratis.</label>
    <div class="fila">
      <input id="mail" type="email" name="email" placeholder="tu@mail.com" required autocomplete="email">
      <input type="hidden" name="embed" value="1">
      <button type="submit">Suscribirme</button>
    </div>
  </form>"""


def bloque_video(video: dict | None, prefijo: str, dia: datetime | None = None) -> str:
    if not video:
        return ""
    if dia and (dia.date() - datetime.fromisoformat(video["fecha"]).date()).days > 8:
        return ""  # un video viejo no se muestra como novedad
    e = html.escape
    guion = video.get("guion") or {}
    transcripcion = " ".join(guion.get(p, "") for p in ("parte1", "parte2")).strip()
    texto = (f'<details class="trans"><summary>Leer lo que dice Lucía</summary><p>{e(transcripcion)}</p></details>'
             if transcripcion else "")
    src = video["video"] if video["video"].startswith("https://") else prefijo + video["video"]
    temas = "".join(f'<li><a href="{e(n["link"])}" target="_blank" rel="noopener">{e(n["titulo"])}</a></li>'
                    for n in video["noticias"])
    return f"""
  <section class="video">
    <video src="{e(src)}#t=0.5" controls playsinline preload="metadata" aria-label="Video de Lucía con las noticias de la semana"></video>
    <div class="video-txt">
      <p class="tag">&gt; Resumen en video · {e(fecha_larga(datetime.fromisoformat(video["fecha"])))}</p>
      <h2>Lucía te cuenta lo más importante de la semana pasada</h2>
      <ol>{temas}</ol>
      <p class="nota-video">Un video nuevo cada lunes con las 5 noticias de mayor score de la semana. Presentadora y voz generadas con IA.</p>
      {texto}
    </div>
  </section>"""


def render(noticias: list[dict], dia: datetime, archivo: list[str], prefijo: str,
           video: dict | None = None, url: str = SITIO + "/") -> str:
    e = html.escape
    titulos = " · ".join(n["titulo"] for n in noticias[:3])
    descripcion = (f"Las 5 noticias de IA más importantes del {fecha_larga(dia).lower()}: {titulos}"
                   if noticias else "Las 5 noticias más importantes de inteligencia artificial del día, en español.")
    tarjetas = []
    for n, nota in enumerate(noticias, 1):
        c = nota["componentes"]
        otros = (f'<p class="otros">También en: {e(", ".join(nota["otros_medios"]))}</p>'
                 if nota["otros_medios"] else "")
        tarjetas.append(f"""
    <article class="nota">
      <div class="rango">{n}</div>
      <div class="cuerpo">
        <div class="meta"><span><span class="medio">{e(nota["medio"])}</span> <span class="cuando">{hace(nota.get("fecha", ""), dia)}</span></span>
          <span class="score" title="Importancia {c['importancia']} · Cobertura {c['cobertura']} · Fuente {c['fuente']} · Recencia {c['recencia']}">Score {nota["score"]:.0f}</span></div>
        <h2><a href="{e(nota["link"])}" target="_blank" rel="noopener">{e(nota["titulo"])}</a></h2>
        <p class="resumen">{e(nota["resumen"])}</p>
        <p class="desc">{e(nota["descripcion"])}</p>
        <div class="barras">
          {''.join(f'<span><i style="width:{c[k]}%"></i>{k.capitalize()}</span>' for k in PESOS)}
        </div>
        {otros}
        <a class="leer" href="{e(nota["link"])}" target="_blank" rel="noopener">Leer en {e(nota["medio"])} →</a>
      </div>
    </article>""")
    if not tarjetas:
        tarjetas.append('<p class="vacio">Hoy no se encontraron noticias. Volvé mañana.</p>')
    enlaces = "".join(
        f'<li><a href="{prefijo}archivo/{d}.html">{fecha_larga(datetime.fromisoformat(d))}</a></li>'
        for d in archivo[:30]
    )
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IA del día · {fecha_larga(dia)}</title>
<meta name="description" content="{e(descripcion[:300])}">
<link rel="canonical" href="{e(url)}">
<link rel="icon" href="{prefijo}favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="IA del día" href="{SITIO}/feed.xml">
<meta name="theme-color" content="#000000">
<meta property="og:type" content="website">
<meta property="og:site_name" content="IA del día">
<meta property="og:locale" content="es_AR">
<meta property="og:title" content="Las 5 noticias de IA del día · {fecha_larga(dia)}">
<meta property="og:description" content="{e(descripcion[:300])}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{SITIO}/og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<style>
  :root {{ --bg:#000; --card:#07100a; --ink:#e4f7ea; --muted:#7ea58a; --line:#163322; --accent:#22e36b; --accent-dim:#0f6b33;
          --mono:ui-monospace,"Cascadia Code",Consolas,monospace; }}
  * {{ box-sizing:border-box; }}
  html {{ color-scheme:dark; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font:17px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif;
         background-image:radial-gradient(ellipse 80% 40% at 50% 0%, rgba(34,227,107,.10), transparent 70%); background-repeat:no-repeat; }}
  ::selection {{ background:var(--accent); color:#000; }}
  .wrap {{ max-width:760px; margin:0 auto; padding:56px 20px 64px; }}
  header .tag {{ font-family:var(--mono); color:var(--accent); font-size:.85rem; letter-spacing:.12em; text-transform:uppercase; margin:0 0 10px; }}
  header h1 {{ font-size:2.4rem; line-height:1.12; margin:0 0 8px; letter-spacing:-.02em; }}
  header h1 span {{ color:var(--accent); text-shadow:0 0 24px rgba(34,227,107,.45); }}
  header p {{ margin:0; color:var(--muted); font-family:var(--mono); font-size:.88rem; }}
  .nota {{ display:flex; gap:18px; background:var(--card); border:1px solid var(--line); border-radius:12px; padding:22px; margin-top:20px;
          transition:border-color .2s, box-shadow .2s; }}
  .nota:hover {{ border-color:var(--accent-dim); box-shadow:0 0 0 1px var(--accent-dim), 0 0 32px rgba(34,227,107,.08); }}
  .rango {{ font-family:var(--mono); font-size:1.7rem; font-weight:700; color:var(--accent); min-width:32px; text-shadow:0 0 16px rgba(34,227,107,.5); }}
  .cuerpo {{ flex:1; min-width:0; }}
  .meta {{ display:flex; justify-content:space-between; gap:12px; font-size:.82rem; color:var(--muted); font-family:var(--mono); }}
  .medio {{ text-transform:uppercase; letter-spacing:.08em; font-weight:600; color:var(--accent); }}
  .score {{ font-variant-numeric:tabular-nums; border:1px solid var(--accent-dim); color:var(--accent); border-radius:99px; padding:0 10px; cursor:help; }}
  h2 {{ font-size:1.3rem; line-height:1.3; margin:6px 0 8px; }}
  h2 a {{ color:inherit; text-decoration:none; }} h2 a:hover {{ color:var(--accent); }}
  .resumen {{ font-weight:600; margin:0 0 6px; }}
  .desc {{ margin:0 0 12px; color:var(--ink); opacity:.88; }}
  .barras {{ display:grid; grid-template-columns:repeat(4,1fr); gap:8px; font-size:.72rem; color:var(--muted); margin-bottom:10px; }}
  .barras span {{ position:relative; display:block; padding-top:7px; }}
  .barras span::before {{ content:""; position:absolute; top:0; left:0; right:0; height:4px; border-radius:2px; background:var(--line); }}
  .barras i {{ position:absolute; top:0; left:0; height:4px; border-radius:2px; background:var(--accent); box-shadow:0 0 8px rgba(34,227,107,.6); }}
  .metodo strong, .archivo strong {{ color:var(--ink); }}
  .otros {{ font-size:.85rem; color:var(--muted); margin:0 0 8px; }}
  .leer {{ color:var(--accent); font-weight:600; text-decoration:none; font-size:.95rem; }}
  .metodo, .archivo {{ margin-top:40px; color:var(--muted); font-size:.9rem; }}
  .archivo ul {{ columns:2; padding-left:18px; }} .archivo a {{ color:var(--accent); }}
  .vacio {{ margin-top:30px; color:var(--muted); }}
  .cuando {{ color:var(--muted); margin-left:6px; }}
  .redes {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:16px; }}
  .redes a {{ font-family:var(--mono); font-size:.8rem; color:var(--accent); text-decoration:none; border:1px solid var(--accent-dim);
             border-radius:99px; padding:3px 12px; }}
  .redes a:hover, .redes a:focus-visible {{ background:var(--accent); color:#000; }}
  a:focus-visible {{ outline:2px solid var(--accent); outline-offset:3px; border-radius:4px; }}
  .trans {{ margin-top:10px; font-size:.85rem; color:var(--muted); }}
  .trans summary {{ cursor:pointer; color:var(--accent); font-family:var(--mono); font-size:.8rem; }}
  .trans p {{ margin:8px 0 0; }}
  .suscribir {{ margin-top:22px; padding:16px 18px; border:1px solid var(--accent-dim); border-radius:12px; background:var(--card); }}
  .suscribir label {{ display:block; margin-bottom:10px; color:var(--muted); }} .suscribir strong {{ color:var(--ink); }}
  .suscribir .fila {{ display:flex; gap:8px; }}
  .suscribir input[type=email] {{ flex:1; min-width:0; background:#000; color:var(--ink); border:1px solid var(--line); border-radius:8px;
                                   padding:10px 12px; font:inherit; }}
  .suscribir input[type=email]:focus {{ outline:2px solid var(--accent); border-color:transparent; }}
  .suscribir button {{ background:var(--accent); color:#000; border:0; border-radius:8px; padding:10px 16px; font-weight:700; cursor:pointer; }}
  footer {{ margin-top:40px; padding-top:20px; border-top:1px solid var(--line); color:var(--muted); font-size:.85rem; }}
  footer a {{ color:var(--accent); }}
  @media (prefers-reduced-motion:reduce) {{ * {{ transition:none !important; }} }}
  .video {{ display:flex; gap:22px; align-items:center; margin-top:28px; padding:18px; border:1px solid var(--accent-dim); border-radius:14px;
           background:linear-gradient(135deg, rgba(34,227,107,.08), var(--card) 60%); box-shadow:0 0 32px rgba(34,227,107,.08); }}
  .video video {{ width:230px; aspect-ratio:9/16; border-radius:10px; background:#000; flex:none; }}
  .video .tag {{ font-family:var(--mono); color:var(--accent); font-size:.78rem; letter-spacing:.1em; text-transform:uppercase; margin:0 0 6px; }}
  .video h2 {{ margin:0 0 10px; }}
  .video ol {{ margin:0 0 10px; padding-left:20px; font-size:.92rem; }}
  .video ol a {{ color:var(--ink); text-decoration:none; }} .video ol a:hover {{ color:var(--accent); }}
  .nota-video {{ margin:0; color:var(--muted); font-size:.8rem; }}
  @media (max-width:560px) {{ .nota {{ flex-direction:column; gap:4px; }} .barras {{ grid-template-columns:repeat(2,1fr); }}
    .video {{ flex-direction:column; }} .video video {{ width:100%; max-width:320px; }} }}
</style>
</head>
<body><div class="wrap">
  <header>
    <p class="tag">&gt; Inteligencia artificial · edición diaria</p>
    <h1>Las <span>5 noticias</span> de IA del día</h1>
    <p>{fecha_larga(dia)} · actualizado a las {dia:%H:%M} (hora de Argentina)</p>
    <nav class="redes" aria-label="Seguinos">
      <a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a>
      <a href="{FACEBOOK}" target="_blank" rel="noopener">Facebook</a>
      <a href="{SITIO}/feed.xml">RSS</a>
    </nav>
  </header>
  {bloque_suscripcion()}
  <main>
  {bloque_video(video, prefijo, dia)}
  {''.join(tarjetas)}
  <section class="metodo">
    <strong>¿Cómo se elige?</strong> Cada día se leen {len(FUENTES)} fuentes y se agrupan los artículos que cuentan
    la misma historia. Score (0-100) = 50% importancia (evaluada por Claude) + 25% cobertura (cuántos medios la publican)
    + 15% reputación de la fuente + 10% recencia. La cobertura pondera cada medio por su reputación, y una historia
    que ya salió en los días anteriores solo vuelve si trae un desarrollo nuevo. Los resúmenes son generados
    automáticamente; el link lleva a la nota original.
  </section>
  <section class="archivo"><strong>Ediciones anteriores</strong><ul>{enlaces}</ul></section>
  </main>
  <footer>
    IA del día · Seguinos en <a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a> y
    <a href="{FACEBOOK}" target="_blank" rel="noopener">Facebook</a>, o suscribite por <a href="{SITIO}/feed.xml">RSS</a>.
  </footer>
</div></body>
</html>
"""


TRABAJO = RAIZ / "trabajo"
CANDIDATAS_JSON = TRABAJO / "candidatas.json"
EVALUACIONES_JSON = TRABAJO / "evaluaciones.json"


def feed_rss(archivo: list[str], ediciones: int = 7) -> str:
    """RSS 2.0 con las noticias de las últimas `ediciones` ediciones (5 por día)."""
    from email.utils import format_datetime
    e = html.escape
    items = []
    for clave in archivo[:ediciones]:
        dia = datetime.fromisoformat(clave).replace(hour=9, tzinfo=ZONA)
        for i, n in enumerate(json.loads((DATOS / f"{clave}.json").read_text(encoding="utf-8")), 1):
            items.append(f"""  <item>
    <title>{e(n["titulo"])}</title>
    <link>{e(n["link"])}</link>
    <guid isPermaLink="false">iadeldia-{clave}-{i}</guid>
    <pubDate>{format_datetime(dia)}</pubDate>
    <source url="{SITIO}/archivo/{clave}">IA del día · {fecha_larga(dia)}</source>
    <description>{e(f"#{i} · Score {n['score']:.0f} · {n['medio']}. {n['resumen']} {n['descripcion']}")}</description>
  </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>IA del día</title>
  <link>{SITIO}/</link>
  <description>Las 5 noticias más importantes de inteligencia artificial de cada día, en español.</description>
  <language>es</language>
{chr(10).join(items)}
</channel>
</rss>
"""


def sitemap(archivo: list[str]) -> str:
    urls = [f"  <url><loc>{SITIO}/</loc><changefreq>daily</changefreq></url>"]
    urls += [f"  <url><loc>{SITIO}/archivo/{d}</loc><lastmod>{d}</lastmod></url>" for d in archivo]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(urls) + "\n</urlset>\n")


def publicar(noticias: list[dict], ahora: datetime) -> None:
    dia = ahora.astimezone(ZONA)
    clave = dia.strftime("%Y-%m-%d")
    DATOS.mkdir(exist_ok=True)
    (DOCS / "archivo").mkdir(parents=True, exist_ok=True)
    (DATOS / f"{clave}.json").write_text(json.dumps(noticias, ensure_ascii=False, indent=2), encoding="utf-8")

    from video import ultimo_registro  # el video de Lucía más reciente (semanal)
    video = ultimo_registro()

    archivo = sorted((p.stem for p in DATOS.glob("????-??-??.json")), reverse=True)
    (DOCS / "archivo" / f"{clave}.html").write_text(
        render(noticias, dia, archivo, "../", video, url=f"{SITIO}/archivo/{clave}"), encoding="utf-8")
    (DOCS / "index.html").write_text(render(noticias, dia, archivo, "", video), encoding="utf-8")
    (DOCS / "feed.xml").write_text(feed_rss(archivo), encoding="utf-8")
    (DOCS / "sitemap.xml").write_text(sitemap(archivo), encoding="utf-8")
    (DOCS / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITIO}/sitemap.xml\n", encoding="utf-8")
    (DOCS / ".nojekyll").touch()

    print(f"\nEdición {clave}:")
    for n, nota in enumerate(noticias, 1):
        print(f"  {n}. [{nota['score']:.0f}] {nota['titulo']} — {nota['medio']}")


def main() -> None:
    modo = sys.argv[1] if len(sys.argv) > 1 else "auto"
    ahora = datetime.now(timezone.utc)

    if modo == "juntar":
        # Paso 1 (sin clave): deja las candidatas para que Claude las evalúe.
        cands = seleccionar(ahora, solo_espanol=False)
        TRABAJO.mkdir(exist_ok=True)
        CANDIDATAS_JSON.write_text(json.dumps(cands, ensure_ascii=False, indent=2), encoding="utf-8")
        (TRABAJO / "candidatas.txt").write_text(texto_candidatas(cands, recientes(ahora)), encoding="utf-8")
        (TRABAJO / "instrucciones.txt").write_text(
            INSTRUCCIONES + "\nFormato de salida (JSON):\n"
            + json.dumps(Evaluaciones.model_json_schema(), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n{len(cands)} candidatas en {CANDIDATAS_JSON.relative_to(RAIZ)}")
        print(f"Escribí las evaluaciones en {EVALUACIONES_JSON.relative_to(RAIZ)} "
              f"siguiendo trabajo/instrucciones.txt y corré: python generar.py publicar")

    elif modo == "publicar":
        # Paso 2 (sin clave): toma las evaluaciones escritas por Claude y publica.
        cands = json.loads(CANDIDATAS_JSON.read_text(encoding="utf-8"))
        evaluaciones = Evaluaciones.model_validate_json(EVALUACIONES_JSON.read_text(encoding="utf-8"))
        ids = {c["id"] for c in cands}
        faltan = ids - {ev.id for ev in evaluaciones.evaluaciones}
        if faltan:
            sys.exit(f"Faltan evaluaciones para las candidatas: {sorted(faltan)}")
        publicar(armar(cands, {ev.id: ev for ev in evaluaciones.evaluaciones}), ahora)

    elif modo == "auto":
        # Todo en un paso: con API key usa Claude; sin clave, solo fuentes en español.
        cands = seleccionar(ahora, solo_espanol=not hay_claude())
        publicar(armar(cands, evaluar_con_claude(cands)), ahora)

    else:
        sys.exit("Uso: python generar.py [juntar | publicar]")


if __name__ == "__main__":
    main()
