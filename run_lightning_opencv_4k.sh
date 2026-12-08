#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"

mode=${1:---render}
case "$mode" in
    --check|--render) ;;
    *) echo "Usage: bash run_lightning_opencv_4k.sh [--check|--render]" >&2; exit 2 ;;
esac

base=/teamspace/studios/this_studio
[[ -d "$base" ]] || base=$PWD
revision=$(git rev-parse --short=12 HEAD)
if ! git diff --quiet HEAD --; then
    echo "The checkout has tracked changes. Use a clean revision so cached chunks match the source." >&2
    exit 1
fi
export SHE_RENDER_DIR="${SHE_RENDER_DIR:-$base/SHE_Film_4K_OpenCV}/$revision"
export SHE_SCREENS_CACHE="$SHE_RENDER_DIR/screens_90s.npz"
export SHE_RENDER_WORKERS="${SHE_RENDER_WORKERS:-2}"
mkdir -p "$SHE_RENDER_DIR"
exec 9>"$SHE_RENDER_DIR/render.lock"
flock -n 9 || { echo "Another render or preflight is using $SHE_RENDER_DIR" >&2; exit 1; }
exec > >(tee -a "$SHE_RENDER_DIR/render.log") 2>&1
echo "SHE $revision $mode — $SHE_RENDER_DIR"

for image in assets/she_teaser_end_card.png assets/screens/clip-02.mp4 assets/screens/dino_clean_19s.mp4 She.wav; do
    [[ -s "$image" ]] || { echo "Required render asset is missing: $image" >&2; exit 1; }
done
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
    sudo apt-get update -qq
    sudo apt-get install -y -qq ffmpeg
fi
if ! python3 -c 'import cv2, numpy, PIL' 2>/dev/null; then
    python3 -m venv "$SHE_RENDER_DIR/venv"
    source "$SHE_RENDER_DIR/venv/bin/activate"
    if ! python3 -c 'import cv2, numpy, PIL' 2>/dev/null; then
        python3 -m pip install opencv-python-headless numpy pillow
    fi
fi

if [[ ! -s "$SHE_SCREENS_CACHE" ]]; then
    python3 -c 'import os; from she_film.generate_screens_cache import build_screens_cache; build_screens_cache(os.environ["SHE_RENDER_DIR"])'
fi
if [[ "$mode" == "--check" ]]; then
    python3 -m she_film.render_3min --stills
    python3 -m she_film.render_3min --chunk 430 435 "$SHE_RENDER_DIR/studio_motion_check.mp4"
    echo "Review stills_full_song/00_contact_sheet.jpg and studio_motion_check.mp4 in $SHE_RENDER_DIR"
else
    python3 -m she_film.render_3min --4k --preserve-grade
fi
