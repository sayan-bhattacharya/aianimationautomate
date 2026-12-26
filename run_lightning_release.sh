#!/usr/bin/env bash
set -euo pipefail

# Canonical Lightning handoff for the approved Python/OpenCV master.
# Run this from a clean checkout of codex/she-lightning-release.
cd -- "$(dirname -- "$0")"

expected="codex/she-lightning-release"
actual=$(git branch --show-current)
[[ "$actual" == "$expected" ]] || {
  echo "Use the approved release branch: $expected (current: $actual)" >&2
  exit 2
}
git diff --quiet HEAD -- || {
  echo "Checkout has tracked changes; use a clean revision for resumable chunks." >&2
  exit 1
}

revision=$(git rev-parse --short=12 HEAD)
base=${SHE_RENDER_BASE:-/teamspace/studios/this_studio/SHE_Film_4K_OpenCV}
export SHE_RENDER_DIR="$base/$revision"
export SHE_RENDER_WORKERS="${SHE_RENDER_WORKERS:-2}"

echo "SHE release $revision"
echo "Output directory: $SHE_RENDER_DIR"

python3 -m she_film.pre_render_code_review
bash run_lightning_opencv_4k.sh --check
bash run_lightning_opencv_4k.sh

master="$SHE_RENDER_DIR/she_full_song_master_4k.mp4"
[[ -s "$master" ]] || { echo "Missing final master: $master" >&2; exit 1; }

ffprobe -v error -show_entries format=duration,size:stream=index,codec_type,width,height,avg_frame_rate,nb_frames,duration \
  -of json "$master" > "$SHE_RENDER_DIR/final_master_ffprobe.json"
sha256sum "$master" > "$SHE_RENDER_DIR/she_full_song_master_4k.sha256"
cat > "$SHE_RENDER_DIR/RENDER_COMPLETE.txt" <<EOF
SHE polished master complete
commit=$revision
branch=$actual
master=$master
ffprobe=$SHE_RENDER_DIR/final_master_ffprobe.json
sha256=$SHE_RENDER_DIR/she_full_song_master_4k.sha256
EOF
cat "$SHE_RENDER_DIR/RENDER_COMPLETE.txt"
