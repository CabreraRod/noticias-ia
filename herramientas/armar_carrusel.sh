#!/usr/bin/env bash
# Arma el carrusel del día en el sandbox de Higgsfield y lo deja en ~/carrusel/AAAA-MM-DD.zip
# Uso: bash armar_carrusel.sh AAAA-MM-DD URL_ILUSTRACION
#   URL_ILUSTRACION: resultado de la imagen IA de la noticia 1 ("-" si no hay).
set -euo pipefail
DIA="$1"; ILUS="${2:--}"
REPO=https://raw.githubusercontent.com/CabreraRod/noticias-ia/main
FOTO=https://d8j0ntlcm91z4.cloudfront.net/user_3Jdpd9WV82oN0slOpY2oyutqHXg/hf_20261222_134446_b04a2620-aed6-42eb-bf75-9de43eb67c3f.png

mkdir -p ~/carrusel && cd ~/carrusel && rm -rf "$DIA" "$DIA.zip"
curl -fsSL -o carrusel.py "$REPO/herramientas/carrusel.py"
curl -fsSL -o render.js "$REPO/herramientas/render.js"
curl -fsSL -o edicion.json "$REPO/datos/$DIA.json"

EXTRA=()
[ "$ILUS" != "-" ] && EXTRA=(--img "1=$ILUS")
python3 carrusel.py edicion.json "$DIA" terminal "$DIA" --foto "$FOTO" "${EXTRA[@]}"
NODE_PATH="$(npm root -g)" node render.js "$DIA"
rm "$DIA"/*.html
(cd "$DIA" && zip -q "../$DIA.zip" ./*.jpg texto.txt)
montage "$DIA"/slide-0[1-4].jpg -tile 4x1 -geometry 270x338+4+4 -background '#1b1b1b' vista.jpg
ls -la "$DIA" "$DIA.zip"
