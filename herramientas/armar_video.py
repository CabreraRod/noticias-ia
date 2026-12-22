"""Une las 2 tomas de Lucía en un solo video. Corre en el sandbox de Higgsfield (ffmpeg + faster-whisper).

Uso:  python3 armar_video.py URL_PARTE1 URL_PARTE2 guion.json
      (guion.json = {"parte1": "...", "parte2": "..."}, el mismo trabajo/guion.json del repo)

Qué hace:
  1. Descarga las tomas y las transcribe con tiempos por palabra.
  2. Muse rellena los segundos que sobran con palabras inventadas: corta cada toma justo
     después de la última palabra del guion.
  3. Une las tomas, comprime (~8 MB por minuto) y guarda resumen.mp4 + 4 cuadros f1..f4.jpg.
  4. Imprime un informe JSON: idioma, transcripción, % del guion dicho, cortes, duración y peso.
"""

import difflib
import os
import json
import re
import subprocess
import sys
import unicodedata

from faster_whisper import WhisperModel

MARGEN = {"parte1": 0.25, "parte2": 0.8}  # segundos después de la última palabra (parte2: deja el saludo final)


NUMEROS = ("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince "
           "dieciseis diecisiete dieciocho diecinueve veinte").split()


def normalizar(texto):
    """Palabras sin tildes; las cifras chicas que escribe whisper ("5") pasan a letras ("cinco")."""
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return [NUMEROS[int(w)] if w.isdigit() and int(w) < len(NUMEROS) else w
            for w in re.findall(r"[a-z0-9]+", t)]


def duracion(archivo):
    salida = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", archivo],
                            capture_output=True, text=True, check=True).stdout
    return float(salida.strip())


def main():
    url1, url2, ruta_guion = sys.argv[1:4]
    guion = json.load(open(ruta_guion, encoding="utf-8"))
    modelo = WhisperModel("small", compute_type="int8")
    informe, cortes = {}, []
    for parte, url in (("parte1", url1), ("parte2", url2)):
        archivo = f"{parte}.mp4"
        subprocess.run(["curl", "-sfL", "-o", archivo, url], check=True)
        segs, info = modelo.transcribe(archivo, language="es", word_timestamps=True)
        palabras = [p for s in segs for p in s.words]
        dichas = [(normalizar(p.word), p.end) for p in palabras]
        plano = [(w, fin) for ws, fin in dichas for w in ws]
        esperado = normalizar(guion[parte])
        m = difflib.SequenceMatcher(a=[w for w, _ in plano], b=esperado, autojunk=False)
        bloques = [b for b in m.get_matching_blocks() if b.size]
        dur = duracion(archivo)
        fin_guion = plano[bloques[-1].a + bloques[-1].size - 1][1] if bloques else dur
        corte = min(dur, fin_guion + MARGEN[parte])
        cortes.append(corte)
        informe[parte] = {
            "transcripcion": " ".join(p.word.strip() for p in palabras),
            "guion_dicho_pct": round(100 * sum(b.size for b in bloques) / max(1, len(esperado))),
            "duracion_toma": round(dur, 2),
            "corte": round(corte, 2),
            "sobrante_cortado": " ".join(w for w, fin in plano if fin > corte) or None,
        }
    filtro = (f"[0:v]trim=0:{cortes[0]},setpts=PTS-STARTPTS[v0];"
              f"[0:a]atrim=0:{cortes[0]},asetpts=PTS-STARTPTS,afade=t=out:st={cortes[0] - 0.15}:d=0.15[a0];"
              f"[1:v]trim=0:{cortes[1]},setpts=PTS-STARTPTS[v1];"
              f"[1:a]atrim=0:{cortes[1]},asetpts=PTS-STARTPTS,afade=t=out:st={cortes[1] - 0.3}:d=0.3[a1];"
              "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "parte1.mp4", "-i", "parte2.mp4", "-filter_complex", filtro,
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "28", "-preset", "medium",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "resumen.mp4"],
                   check=True)
    total = duracion("resumen.mp4")
    for i, t in enumerate((3, cortes[0] - 2, cortes[0] + 2, total - 2), 1):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(max(0, t)), "-i", "resumen.mp4", "-frames:v", "1",
                        "-vf", "scale=240:-1", "-q:v", "5", f"f{i}.jpg"], check=True)
    informe["resumen"] = {"duracion": round(total, 2),
                          "mb": round(os.path.getsize("resumen.mp4") / 1e6, 1)}
    print(json.dumps(informe, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
