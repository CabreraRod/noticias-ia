"""Newsletter diaria por mail (Buttondown): las 5 noticias del día en un mail.

Uso (lo corre la tarea diaria, después de publicar la edición):
  python newsletter.py vista [AAAA-MM-DD]    deja trabajo/newsletter.html para revisar (no envía nada)
  python newsletter.py publicar [AAAA-MM-DD] crea el mail en Buttondown y lo registra en datos/newsletter/

Configuración (variables de entorno de la tarea):
  BUTTONDOWN_API_KEY   clave de la API de Buttondown. Sin clave no se envía nada (y no es un error).
  BUTTONDOWN_ESTADO    "draft" (por defecto: queda como borrador para revisarlo en Buttondown)
                       o "about_to_send" (se envía a los suscriptores).
"""

from __future__ import annotations

import html
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timezone

from generar import DATOS, FACEBOOK, INSTAGRAM, SITIO, TRABAJO, ZONA, fecha_larga

API = "https://api.buttondown.com/v1/emails"
REGISTRO = DATOS / "newsletter"
VERDE, NEGRO, TINTA, GRIS, LINEA = "#22e36b", "#000000", "#e9f8ee", "#8fb39a", "#1d3b28"


def hoy() -> str:
    return datetime.now(timezone.utc).astimezone(ZONA).date().isoformat()


def corto(texto: str, largo: int) -> str:
    return texto if len(texto) <= largo else texto[:largo].rsplit(" ", 1)[0].rstrip(",.:;") + "…"


def armar(clave: str) -> tuple[str, str]:
    """Devuelve (asunto, html) del mail de la edición `clave`."""
    notas = json.loads((DATOS / f"{clave}.json").read_text(encoding="utf-8"))
    if not notas:
        raise SystemExit(f"La edición {clave} no tiene noticias.")
    e = html.escape
    dia = datetime.fromisoformat(clave)
    asunto = f"IA del día: {corto(notas[0]['titulo'], 70)}"
    previa = " · ".join(n["titulo"] for n in notas[1:4])

    video = ""
    ruta_video = DATOS / "videos" / f"{clave}.json"
    if ruta_video.exists():
        video = f"""
<tr><td style="padding:0 28px 8px">
  <a href="{SITIO}/" style="display:block;border:1px solid {VERDE};border-radius:12px;padding:16px 18px;color:{TINTA};text-decoration:none">
    <span style="font-family:Consolas,Menlo,monospace;font-size:12px;letter-spacing:2px;color:{VERDE}">&gt; NUEVO VIDEO SEMANAL</span><br>
    <strong style="font-size:17px">Lucía te cuenta lo más importante de la semana →</strong>
  </a>
</td></tr>"""

    items = []
    for i, n in enumerate(notas, 1):
        items.append(f"""
<tr><td style="padding:18px 28px;border-top:1px solid {LINEA}">
  <div style="font-family:Consolas,Menlo,monospace;font-size:12px;letter-spacing:1px;color:{GRIS};margin-bottom:6px">
    <span style="color:{VERDE};font-size:20px;font-weight:bold">{i:02d}</span>&nbsp;&nbsp;{e(n['medio']).upper()} · SCORE {n['score']:.0f}
  </div>
  <a href="{e(n['link'])}" style="font-size:19px;line-height:1.3;font-weight:bold;color:{TINTA};text-decoration:none">{e(n['titulo'])}</a>
  <p style="margin:8px 0 0;font-size:15px;line-height:1.5;color:{TINTA}">{e(n['resumen'])}</p>
  <p style="margin:6px 0 0;font-size:14px;line-height:1.5;color:{GRIS}">{e(n['descripcion'])}</p>
  <a href="{e(n['link'])}" style="display:inline-block;margin-top:8px;font-size:14px;font-weight:bold;color:{VERDE};text-decoration:none">Leer en {e(n['medio'])} →</a>
</td></tr>""")

    cuerpo = f"""<!-- buttondown-editor-mode: plaintext -->
<div style="display:none;max-height:0;overflow:hidden">{e(previa)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{NEGRO}">
<tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:{NEGRO};color:{TINTA};font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;border:1px solid {LINEA};border-radius:14px">
<tr><td style="padding:28px 28px 18px">
  <div style="font-family:Consolas,Menlo,monospace;font-size:12px;letter-spacing:3px;color:{VERDE};font-weight:bold">&gt; IA DEL DÍA</div>
  <h1 style="margin:10px 0 6px;font-size:28px;line-height:1.15;color:{TINTA}">Las <span style="color:{VERDE}">5 noticias</span> de IA de hoy</h1>
  <div style="font-family:Consolas,Menlo,monospace;font-size:13px;color:{GRIS}">{fecha_larga(dia)}</div>
</td></tr>{video}{''.join(items)}
<tr><td style="padding:20px 28px 28px;border-top:1px solid {LINEA};font-size:13px;line-height:1.6;color:{GRIS}">
  El ranking usa un score de 0 a 100: importancia, cobertura, reputación del medio y recencia.
  <a href="{SITIO}/" style="color:{VERDE}">Ver la edición en la web</a> ·
  <a href="{INSTAGRAM}" style="color:{VERDE}">Instagram</a> ·
  <a href="{FACEBOOK}" style="color:{VERDE}">Facebook</a>
</td></tr>
</table>
</td></tr>
</table>"""
    return asunto, cuerpo


def vista(clave: str) -> None:
    asunto, cuerpo = armar(clave)
    TRABAJO.mkdir(exist_ok=True)
    (TRABAJO / "newsletter.html").write_text(
        f"<!DOCTYPE html><meta charset='utf-8'><title>{html.escape(asunto)}</title><body style='margin:0;background:#000'>"
        + cuerpo, encoding="utf-8")
    print(f"Asunto: {asunto}\nVista previa en trabajo/newsletter.html")


def publicar(clave: str) -> None:
    registro = REGISTRO / f"{clave}.json"
    if registro.exists():
        print(f"YA ENVIADA: la newsletter del {clave} ya está registrada ({registro.name}).")
        return
    clave_api = os.environ.get("BUTTONDOWN_API_KEY", "").strip()
    if not clave_api:
        print("SIN CLAVE: falta BUTTONDOWN_API_KEY en el entorno; no se envía la newsletter.")
        return
    estado = os.environ.get("BUTTONDOWN_ESTADO", "draft").strip() or "draft"
    asunto, cuerpo = armar(clave)
    pedido = urllib.request.Request(
        API, method="POST",
        data=json.dumps({"subject": asunto, "body": cuerpo, "status": estado}).encode("utf-8"),
        headers={"Authorization": f"Token {clave_api}", "Content-Type": "application/json",
                 "X-API-Version": "2026-04-01", "X-Buttondown-Live-Dangerously": "true"})
    try:
        with urllib.request.urlopen(pedido, timeout=60) as r:
            respuesta = json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as err:
        sys.exit(f"Buttondown respondió {err.code}: {err.read().decode('utf-8', 'replace')[:500]}")
    REGISTRO.mkdir(parents=True, exist_ok=True)
    registro.write_text(json.dumps({"fecha": clave, "id": respuesta.get("id"), "estado": respuesta.get("status", estado),
                                    "asunto": asunto}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Newsletter {clave} creada en Buttondown como '{respuesta.get('status', estado)}': {asunto}")


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else ""
    clave = sys.argv[2] if len(sys.argv) > 2 else hoy()
    date.fromisoformat(clave)
    if modo == "vista":
        vista(clave)
    elif modo == "publicar":
        publicar(clave)
    else:
        sys.exit(__doc__)
