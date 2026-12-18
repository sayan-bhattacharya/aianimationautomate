#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")"
command -v ffmpeg >/dev/null || { echo "ffmpeg is required" >&2; exit 1; }

revision=$(git rev-parse --short=12 HEAD)
base=${SHE_PREVIEW_DIR:-/teamspace/studios/this_studio/SHE_Film_4K_OpenCV}
out="$base/shadow_study_4k/$revision"
mkdir -p "$out"

echo "Rendering approved-compositor shadow study at $out"
python3 -m she_film.render_3min --chunk 20 35 "$out/early_mushrooms_20_35_1080p.mp4"
python3 -m she_film.render_3min --chunk 190 205 "$out/tree_growth_190_205_1080p.mp4"

upscale_with_audio() {
    local source=$1
    local start=$2
    local duration=$3
    local target=$4
    ffmpeg -y -i "$source" -ss "$start" -i She.wav -t "$duration" \
        -map 0:v:0 -map 1:a:0 \
        -vf 'scale=3840:2160:flags=lanczos,unsharp=5:5:0.25:5:5:0.0' \
        -c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p \
        -c:a aac -b:a 320k -movflags +faststart "$target"
}

upscale_with_audio "$out/early_mushrooms_20_35_1080p.mp4" 20 15 \
    "$out/early_mushrooms_20_35_4k.mp4"
upscale_with_audio "$out/tree_growth_190_205_1080p.mp4" 190 15 \
    "$out/tree_growth_190_205_4k.mp4"

echo "Preview files:"
printf '  %s\n' "$out/early_mushrooms_20_35_4k.mp4"
printf '  %s\n' "$out/tree_growth_190_205_4k.mp4"
