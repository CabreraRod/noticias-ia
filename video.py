"""Video de Lucía una vez por semana (los lunes): las 5 noticias de mayor score de la semana pasada (lunes a domingo).

Uso (lo corre la tarea diaria, después de publicar la edición del día):
  python video.py preparar     ¿toca video hoy? Si toca, elige las 5 noticias -> trabajo/video.json
  python video.py prompts      valida trabajo/guion.json y arma los 2 prompts de Muse -> trabajo/prompts.json
  python video.py registrar URL_O_RUTA
                               guarda datos/videos/AAAA-MM-DD.json; luego `python generar.py publicar`
                               vuelve a armar la portada con el video.

Los pasos con Higgsfield (generar, recortar, unir) están en TAREA_DIARIA.md.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from generar import DATOS, TRABAJO, ZONA, tokens_de

LUNES = 0  # date.weekday()
CANTIDAD = 5
VIDEOS = DATOS / "videos"
VIDEO_JSON = TRABAJO / "video.json"
GUION_JSON = TRABAJO / "guion.json"
PROMPTS_JSON = TRABAJO / "prompts.json"
PALABRAS_MIN, PALABRAS_MAX = 50, 68  # por parte de 30 s (Lucía habla ~2,3 palabras/s)

# Imagen de Lucía con el look rave (top opaco): job de Higgsfield usado como referencia.
IMAGEN_LUCIA = "d917ec18-70bb-484c-ba7a-ffd3a7975e11"
ESCENA = ("Vertical news-presenter video. The woman from the reference image, a news host in her rave look, "
          "stands in a dark warehouse with green laser lights, looking straight into the camera, ")
VOZ = ("Her voice: young woman, warm, bright and energetic, clear diction, speaks neutral Latin American "
       "Spanish at a lively but clear pace. She says exactly, word for word, in Spanish: ")
ACCION = {
    "parte1": "gesturing naturally like an energetic social-media journalist opening her show. ",
    "parte2": ("continuing her show mid-broadcast (no greeting), gesturing naturally like an energetic "
               "social-media journalist, and waves goodbye at the end. "),
}


def hoy() -> date:
    return datetime.now(timezone.utc).astimezone(ZONA).date()


def ultimo_video() -> date | None:
    fechas = [date.fromisoformat(p.stem) for p in VIDEOS.glob("????-??-??.json")]
    return max(fechas, default=None)


def similares(a: dict, b: dict) -> bool:
    if a["link"] == b["link"]:
        return True
    ta = tokens_de(a.get("titulo_original") or a["titulo"])
    tb = tokens_de(b.get("titulo_original") or b["titulo"])
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= 0.5


def mejores(dia: date) -> list[dict]:
    """Las CANTIDAD noticias de mayor score de la semana pasada (los 7 días anteriores a `dia`)."""
    notas = []
    for i in range(1, 8):
        d = dia - timedelta(days=i)
        p = DATOS / f"{d.isoformat()}.json"
        if p.exists():
            for n in json.loads(p.read_text(encoding="utf-8")):
                notas.append({**n, "edicion": d.isoformat()})
    elegidas: list[dict] = []
    for n in sorted(notas, key=lambda n: -n["score"]):
        if not any(similares(n, e) for e in elegidas):
            elegidas.append(n)
        if len(elegidas) == CANTIDAD:
            break
    return elegidas


def preparar() -> None:
    dia, ultimo = hoy(), ultimo_video()
    if dia.weekday() != LUNES:
        proximo = dia + timedelta(days=(LUNES - dia.weekday()) % 7)
        print(f"NO TOCA VIDEO: el video es los lunes, el próximo toca el {proximo}.")
        return
    if ultimo == dia:
        print(f"NO TOCA VIDEO: el video de hoy ({dia}) ya está registrado.")
        return
    notas = mejores(dia)
    if len(notas) < CANTIDAD:
        print(f"NO TOCA VIDEO: hay solo {len(notas)} noticias en la semana pasada.")
        return
    TRABAJO.mkdir(exist_ok=True)
    VIDEO_JSON.write_text(json.dumps({"fecha": dia.isoformat(), "noticias": notas},
                                     ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"TOCA VIDEO ({dia}). Las {CANTIDAD} noticias de mayor score de la semana pasada:")
    for i, n in enumerate(notas, 1):
        print(f"  {i}. [{n['score']:.0f}] ({n['edicion']}) {n['titulo']}\n     {n['resumen']}")
    print(f"\nEscribí {GUION_JSON.relative_to(DATOS.parent)} y corré: python video.py prompts")


def contar(texto: str) -> int:
    return len(re.findall(r"\w+", texto))


def prompts() -> None:
    guion = json.loads(GUION_JSON.read_text(encoding="utf-8"))
    errores = []
    for parte in ("parte1", "parte2"):
        texto = guion.get(parte, "").strip()
        n = contar(texto)
        if not PALABRAS_MIN <= n <= PALABRAS_MAX:
            errores.append(f"{parte} tiene {n} palabras (tiene que tener entre {PALABRAS_MIN} y {PALABRAS_MAX})")
        if re.search(r"\d", texto):
            errores.append(f"{parte} tiene cifras: escribí los números con letras")
        if '"' in texto:
            errores.append(f"{parte} tiene comillas dobles: sacalas")
    if not guion.get("parte1", "").lstrip().startswith("Hola"):
        errores.append('parte1 tiene que empezar con el saludo "Hola, hola, soy Lucía..."')
    if errores:
        sys.exit("Guion inválido:\n  - " + "\n  - ".join(errores))
    salida = {
        "imagen": IMAGEN_LUCIA,
        **{p: ESCENA + ACCION[p] + VOZ + f'"{guion[p].strip()}"' for p in ("parte1", "parte2")},
        "guion": guion,
    }
    PROMPTS_JSON.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Prompts listos en {PROMPTS_JSON.relative_to(DATOS.parent)} "
          f"({contar(guion['parte1'])} + {contar(guion['parte2'])} palabras).")


def registrar(fuente: str) -> None:
    info = json.loads(VIDEO_JSON.read_text(encoding="utf-8"))
    guion = json.loads(GUION_JSON.read_text(encoding="utf-8"))
    if not (fuente.startswith("https://") or (DATOS.parent / "docs" / fuente).exists()):
        sys.exit(f"No existe docs/{fuente} y no es una URL https://")
    VIDEOS.mkdir(parents=True, exist_ok=True)
    registro = {
        "fecha": info["fecha"],
        "video": fuente,
        "noticias": [{"titulo": n["titulo"], "link": n["link"], "medio": n["medio"],
                      "score": n["score"], "edicion": n["edicion"]} for n in info["noticias"]],
        "guion": guion,
    }
    (VIDEOS / f"{info['fecha']}.json").write_text(json.dumps(registro, ensure_ascii=False, indent=2),
                                                  encoding="utf-8")
    print(f"Video registrado: datos/videos/{info['fecha']}.json. Ahora corré: python generar.py publicar")


def ultimo_registro() -> dict | None:
    """El video más reciente, para mostrarlo en la portada (lo usa generar.py)."""
    ultimo = ultimo_video()
    if not ultimo:
        return None
    return json.loads((VIDEOS / f"{ultimo.isoformat()}.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else ""
    if modo == "preparar":
        preparar()
    elif modo == "prompts":
        prompts()
    elif modo == "registrar" and len(sys.argv) == 3:
        registrar(sys.argv[2])
    else:
        sys.exit(__doc__)
