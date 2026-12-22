"""Arma el carrusel de Instagram/Facebook (1080x1350) con las 5 noticias de una edición.

Uso:  python3 carrusel.py edicion.json AAAA-MM-DD ESTILO SALIDA/ [--foto URL] [--img N=URL ...]
      ESTILO: terminal | claro
      --img 1=URL agrega una ilustración arriba de la noticia 1 (variante con imagen IA).

Escribe SALIDA/slide-01.html ... slide-07.html (portada, 5 noticias, cierre) y SALIDA/texto.txt
(el texto de la publicación). Para pasarlas a JPG: node render.js SALIDA/  (Playwright + Chromium).
"""

import html
import json
import sys
from datetime import date

MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
DIAS = "lunes martes miércoles jueves viernes sábado domingo".split()
FUENTES = ('<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700'
           '&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">')

TEMAS = {
    "terminal": dict(bg="#000", ink="#e9f8ee", muted="#86ab92", accent="#22e36b", card="#07120b",
                     line="#174a2a", glow="radial-gradient(ellipse 90% 55% at 50% 0%, rgba(34,227,107,.22), transparent 70%)"),
    "claro": dict(bg="#f2f6f3", ink="#07120b", muted="#4c6a56", accent="#0aa84a", card="#ffffff",
                  line="#cfe3d6", glow="radial-gradient(ellipse 90% 55% at 100% 0%, rgba(34,227,107,.25), transparent 70%)"),
}


def css(t):
    return f"""
*{{box-sizing:border-box;margin:0}}
body{{width:1080px;height:1350px;overflow:hidden;background:{t['bg']};background-image:{t['glow']};color:{t['ink']};
  font-family:'Space Grotesk',sans-serif;position:relative}}
.mono{{font-family:'JetBrains Mono',monospace}}

.top{{z-index:2;position:absolute;top:64px;left:80px;right:80px;display:flex;justify-content:space-between;font-size:26px;
  letter-spacing:.14em;text-transform:uppercase;color:{t['accent']};font-weight:700}}
.pie{{position:absolute;bottom:60px;left:80px;right:80px;display:flex;justify-content:space-between;align-items:center;
  font-size:26px;color:{t['muted']}}}
.dots{{display:flex;gap:10px}} .dots i{{width:12px;height:12px;border-radius:6px;background:{t['line']}}}
.dots i.on{{width:36px;background:{t['accent']}}}
.num{{font-size:200px;line-height:.85;font-weight:700;color:{t['accent']};letter-spacing:-.04em;
  text-shadow:0 0 40px {t['accent']}55}}
h1{{font-size:84px;line-height:1.02;letter-spacing:-.025em;font-weight:700}}
h1 span{{color:{t['accent']}}}
h2{{font-size:62px;line-height:1.08;letter-spacing:-.02em;font-weight:700}}
.res{{font-size:40px;line-height:1.38;color:{t['ink']};opacity:.86}}
.meta{{display:flex;gap:18px;align-items:center;font-size:26px;text-transform:uppercase;letter-spacing:.08em}}
.medio{{color:{t['accent']};font-weight:700}}
.pill{{border:2px solid {t['accent']};color:{t['accent']};border-radius:99px;padding:6px 20px;font-weight:700}}
.barras{{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;font-size:22px;color:{t['muted']}}}
.barras b{{display:block;height:8px;border-radius:4px;background:{t['line']};margin-bottom:10px;position:relative;overflow:hidden}}
.barras b i{{position:absolute;inset:0 auto 0 0;background:{t['accent']}}}
.ilus{{width:920px;height:420px;border-radius:28px;object-fit:cover;border:2px solid {t['line']}}}
"""


def corto(texto, largo=46):
    if len(texto) <= largo:
        return texto
    return texto[:largo].rsplit(" ", 1)[0].rstrip(",.:;") + "…"


def pagina(t, cuerpo, n, total, fecha_corta):
    dots = "".join(f'<i class="{"on" if i == n else ""}"></i>' for i in range(1, total + 1))
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">{FUENTES}<style>{css(t)}</style></head><body>
<div class="top mono"><span>&gt; IA del día</span><span>{fecha_corta}</span></div>
{cuerpo}
<div class="pie mono"><span>@ia.deldia</span><div class="dots">{dots}</div></div>
</body></html>"""


def main():
    ruta, dia, estilo, salida = sys.argv[1:5]
    resto = sys.argv[5:]
    foto = resto[resto.index("--foto") + 1] if "--foto" in resto else ""
    imgs = {int(a.split("=", 1)[0]): a.split("=", 1)[1] for i, a in enumerate(resto) if resto[i - 1] == "--img"}
    t = TEMAS[estilo]
    notas = json.load(open(ruta, encoding="utf-8"))[:5]
    d = date.fromisoformat(dia)
    corta = f"{d.day} {MESES[d.month - 1][:3]} {d.year}"
    larga = f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}".capitalize()
    e = html.escape
    total = len(notas) + 2
    import os
    os.makedirs(salida, exist_ok=True)
    slides = []

    retrato = (f'<div style="position:absolute;right:0;bottom:0;width:820px;height:900px">'
               f'<img src="{e(foto)}" style="width:100%;height:100%;object-fit:cover;object-position:55% 25%">'
               f'<div style="position:absolute;inset:0;background:linear-gradient(to right,{t["bg"]},transparent 40%),'
               f'linear-gradient(to bottom,{t["bg"]},transparent 30%),linear-gradient(to top,{t["bg"]} 4%,transparent 30%)"></div>'
               f'</div>' if foto else "")
    slides.append(f"""{retrato}
<div style="position:absolute;top:170px;left:80px;width:880px">
  <p class="mono" style="font-size:30px;color:{t['muted']};margin-bottom:24px">{larga}</p>
  <h1 style="font-size:96px">Las <span>5 noticias</span><br>de IA más importantes<br>de hoy</h1>
</div>
<div class="mono" style="position:absolute;left:80px;bottom:150px;font-size:34px;color:{t['accent']};font-weight:700">Deslizá →</div>""")

    for i, n in enumerate(notas, 1):
        c = n["componentes"]
        barras = "".join(f'<div><b><i style="width:{c[k]}%"></i></b>{k.capitalize()}</div>'
                         for k in ("importancia", "cobertura", "fuente", "recencia"))
        ilus = f'<img class="ilus" src="{e(imgs[i])}" style="margin-bottom:44px">' if i in imgs else ""
        tam = "56px" if ilus else "70px"
        slides.append(f"""
<div style="position:absolute;top:150px;left:80px;right:80px;bottom:150px;display:flex;flex-direction:column;justify-content:{'flex-start' if ilus else 'center'}">
  {ilus}
  {'' if ilus else f'<div class="num">0{i}</div>'}
  <div class="meta mono" style="margin:{'0' if ilus else '28px'} 0 26px">{'<span class="pill">0' + str(i) + '</span>' if ilus else ''}<span class="medio">{e(n['medio'])}</span><span class="pill">Score {n['score']:.0f}</span></div>
  <h2 style="font-size:{tam};margin-bottom:28px">{e(n['titulo'])}</h2>
  <p class="res" style="margin-bottom:44px">{e(n['resumen'])}</p>
  <div class="barras mono">{barras}</div>
</div>""")

    slides.append(f"""
<div style="position:absolute;top:0;bottom:0;left:80px;right:80px;display:flex;flex-direction:column;justify-content:center;align-items:flex-start">
  {f'<img src="{e(foto)}" style="width:220px;height:220px;border-radius:50%;object-fit:cover;border:4px solid {t["accent"]};box-shadow:0 0 60px {t["accent"]}66;margin-bottom:48px">' if foto else ''}
  <h1 style="font-size:76px;margin-bottom:30px">Todas las noticias, <span>cada día a las 9</span></h1>
  <p class="res" style="margin-bottom:44px">Resúmenes, links a cada medio y cómo se calcula el score. Y cada 4 días, Lucía te lo cuenta en video.</p>
  <div class="mono" style="font-size:40px;font-weight:700;color:{t['accent']};margin-bottom:18px">iadeldia.vercel.app</div>
  <div class="mono" style="font-size:28px;color:{t['muted']}">Link en la bio · Seguinos para no perderte nada</div>
</div>""")

    numeros = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
    texto = (f"🤖 Las 5 noticias de IA más importantes de hoy, {larga[0].lower() + larga[1:]}:\n\n"
             + "\n".join(f"{numeros[i]} {n['titulo']}" for i, n in enumerate(notas))
             + "\n\n👉 Resúmenes y links a cada medio en iadeldia.vercel.app (link en la bio)"
             + "\n\n#InteligenciaArtificial #IA #NoticiasIA #Tecnología #IAdelDía")
    with open(f"{salida}/texto.txt", "w", encoding="utf-8") as f:
        f.write(texto + "\n")

    for k, cuerpo in enumerate(slides, 1):
        with open(f"{salida}/slide-{k:02d}.html", "w", encoding="utf-8") as f:
            f.write(pagina(t, cuerpo, k, total, corta))
    print(f"{len(slides)} slides en {salida}/")


if __name__ == "__main__":
    main()
