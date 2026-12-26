# Pipeline: how SHE is composed, rendered and verified

This document describes the technical pipeline in plain language first and
module names second, so a client can follow the shape of the work and a
programmer can find every part.

## Overview

```mermaid
flowchart TD
    A[Cleaned sprites and plates] --> B[Frame compositor]
    C[Audio features per frame] --> B
    D[Frame clock: 445s at 24fps] --> B
    B --> E[Chunk renders, about 45s each]
    E --> F[Stitch with original audio]
    F --> G[1080p master for review]
    G --> H{Director approval}
    H -->|revise| B
    H -->|approve| I[4K Lanczos upscale]
    I --> J[ffprobe, checksum, delivery]
```

## The compositor

The film is composed frame by frame in Python with OpenCV. Each frame is a
function of time: given a timestamp, the compositor knows the sun position,
the light state, which mushrooms have grown, where each dinosaur stands, how
the water reflects, and what the audio is doing at that instant. Because a
frame depends only on time, any range of the film can be proofed, rendered or
re-rendered independently. That single property is what makes the staged
method in [PLANNING.md](PLANNING.md) possible.

Key modules in `she_film/`:

| Module | Responsibility |
| --- | --- |
| `clock.py` | The frame clock: 445 seconds, 24 fps, scene timing |
| `frame.py` | Frame composition: sky, dunes, water, cast, grade |
| `actors.py` | Mushroom, tree and dinosaur behaviour and placement |
| `plates.py` | Background plates and scene layers |
| `water.py` | Water surface, wave bands and reflections |
| `mushroom_shadows.py` | Projected mushroom shadows and grounding |
| `grade.py` | Colour grade across day, night and dawn |
| `outro.py` | Closing room, screens and credits |
| `video_sprites.py` | Video based sprite handling |
| `render_3min.py` | Chunk rendering, stitching, upscale, entry point |

## Light, shadow and reflection

The look is built from consistent physical cues rather than decoration:

- One sun and one moon, with light direction carried through every object.
- Mushrooms cast projected shadows that arrive with their growth, so the
  cast sits in the dune instead of floating on it.
- Reflections in the water are wave broken and dimmer than their source.
  The moon reflection is pronounced at night; the aurora reflection is kept
  very mild, so the water stays clean.
- Daytime objects are calm and still, with only the far mushroom keeping a
  slight life. Night may shimmer a little. Motion is a budget, spent where
  the music asks for it.

## Audio synchronisation

The track is analysed once into per frame features
(`audio_features_24fps.npy` with `audio_features_meta.json`). Visual events,
such as the water ripples answering the pop sounds near 1:51, are placed on
analysed onsets and then judged by ear in proof clips. Analysis proposes,
the ear disposes. The original audio is copied into the master unchanged;
the picture is built to fit the music, never the reverse.

## Chunked rendering

The full film is 10,680 frames. It renders as ten chunks of about 45 seconds:

- Each chunk is encoded and validated independently.
- A rerun reuses validated chunks and renders only what is missing, so a
  disconnected cloud session costs one chunk, not the film.
- Workers render chunks in parallel where memory allows. On the release
  render, aggregate speed was about 2.1 frames per second, an 84 minute
  class job for the full film, estimated up front from measured rate.
- Frames are piped to FFmpeg for encoding, stitching and AAC audio muxing.

Entry points:

```bash
# Release branch, full audited render on Lightning Studio
bash run_lightning_release.sh

# Main branch OpenCV render script
bash run_lightning_opencv_4k.sh

# Compositor directly
python3 -m she_film.render_3min
python3 -m she_film.render_3min --upscale-only --4k
```

## 1080p first, 4K at the end

The film is rendered natively at 1920x1080. Review, polish and approval all
happen at 1080p, where iteration is fast and cheap. Only the approved master
is upscaled to 3840x2160 with a Lanczos filter and restrained sharpening.

This is stated plainly because it matters commercially: an upscale presents
smoothly on large screens and satisfies platform 4K delivery, and it does
not invent detail. If a feature feels soft, the honest fix is in the source
render for that moment, not in a larger file.

## Verification

Every master is measured, not trusted:

```bash
ffprobe -v error -show_entries \
  stream=codec_type,width,height,avg_frame_rate,nb_frames,duration \
  -of json she_full_song_master.mp4
sha256sum she_full_song_master.mp4
```

Checks before a version is shown for review:

- Dimensions 1920x1080, 24 fps, 10,680 frames, 445.000 seconds.
- Original audio present and unchanged.
- Spot frames at every locked moment: intro cards, mushroom growth, pop
  ripples, aurora night, tree, dinosaur caravan, closing room, credits.
- Segment boundaries inspected on both sides for jumps, colour shifts or
  frozen frames.
- Luminance compared against the previous version when a pass claims to fix
  dullness, so cleaner is a measurement, not an adjective.
- Checksum recorded with the version, so the approved file is identifiable
  forever.

## Experiments that stay experiments

The repository also carries Blender depth of field notebooks, Colab render
notebooks and aerial plates. They are research paths, clearly separated from
the approved compositor. An experiment graduates into the film only through
the same proof and lock gate as everything else. That separation protects
the master from promising ideas that have not yet survived review.
