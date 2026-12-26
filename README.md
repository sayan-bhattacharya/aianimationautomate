# SHE: a staged planning and execution framework for animated film

**SHE** is a 7 minute 25 second visual music film, and this repository is the
working system that planned, built, reviewed and rendered it. It is written
for filmmakers, content creators, small studios and clients who want to see
how a film can be broken into small, verifiable stages, each with a clear
decision gate, instead of one large leap of faith.

Presented by **Between The Notes Studio**. Music by **Drone Watch**
(original sound by Atandra Chakraborty). A film by **Sayan Bhattacharya**.

[![Watch the SHE teaser](assets/teaser_stills/SHE_Teaser_Thumb_V2_Pagoda_Sun_LowAngle.jpg)](https://www.youtube.com/watch?v=AZGOTzeI6-g)

<p align="center">
  <img src="assets/teaser_preview.gif" alt="SHE teaser preview" width="640" />
</p>

## What this is

SHE is a calm coastal world rendered frame by frame by a Python compositor:
tiered pagoda mushrooms grow at sunrise, aurora crosses a night sky, dinosaurs
walk a shoreline, a tree emerges, and the film closes in a quiet room of
screens. Every frame is composed in code from cleaned sprites, procedural
light, shadows, reflections and audio-synchronised timing. Nothing is a
single generated clip pasted end to end.

The repository therefore has two values at once:

1. **A finished film pipeline.** Sprites, compositor, chunked renderer,
   verification and delivery steps that produced a verified master.
2. **A planning and executive tool.** A repeatable method for turning an
   artistic brief into staged, reviewable, resumable work, so a creator or a
   client can approve direction early, control cost, and never pay for a full
   render before the look is locked.

## Who it is for

| Reader | What to read first | What you get |
| --- | --- | --- |
| Filmmaker or content creator | [docs/PLANNING.md](docs/PLANNING.md) | The staged method, from brief to upload |
| Client or producer | This README, then [docs/REVIEW_AND_QC.md](docs/REVIEW_AND_QC.md) | How decisions are locked and quality is checked |
| Programmer or technical artist | [docs/PIPELINE.md](docs/PIPELINE.md) | Orchestrator, compositor, chunked rendering, verification |
| Artist or asset maker | [docs/SPRITES.md](docs/SPRITES.md) | How sprites are made, cleaned and integrated |

## The film in numbers

| Fact | Value |
| --- | --- |
| Runtime | 7:25, 445.000 seconds |
| Native render | 1920x1080, 24 fps, 10,680 frames |
| Compositor | Python with OpenCV, frames piped to FFmpeg |
| Render shape | Ten resumable chunks of about 45 seconds |
| Audio | Original track, synchronised by frame clock and audio features |
| Delivery | 1080p master first for review, 4K upscale only after approval |

Honesty note: the film is rendered natively at 1080p. The 4K deliverable is a
careful Lanczos upscale of the approved 1080p master with restrained
sharpening. It presents smoothly on large screens, and it does not invent
detail that was never rendered. This repository says so plainly, because
clients deserve to know exactly what they are approving.

## The staged method at a glance

```mermaid
flowchart LR
    A[Brief and witness] --> B[Treatment and beats]
    B --> C[Assets and sprites]
    C --> D[Scene decomposition]
    D --> E[Proof clips]
    E --> F{Review gate}
    F -->|revise| E
    F -->|lock| G[Chunked render]
    G --> H[Polish passes]
    H --> I[QC and verification]
    I --> J[Delivery and upload]
```

The rule that makes the method work: **no stage spends serious time or money
until the previous stage has been seen and approved.** A seven second proof
clip costs minutes. A full render costs hours and cloud credits. The proof
comes first, always. The full literature is in
[docs/PLANNING.md](docs/PLANNING.md).

## Quick start

Render paths already in this repository:

- **Lightning Studio release render:** branch `codex/she-lightning-release`,
  run `bash run_lightning_release.sh`. It audits, runs preflight stills,
  renders resumable chunks, stitches, verifies with ffprobe and writes a
  checksum and completion record.
- **OpenCV render script on main:** `bash run_lightning_opencv_4k.sh`.
- **Colab notebooks:** `SHE_Full_Song_Master_Render_Colab.ipynb`,
  `SHE_4K_Master_And_Teaser_Colab.ipynb` and
  `SHE_4K_Blender_DoF_Colab.ipynb` for GPU and Blender depth of field
  experiments.
- **Compositor entry point:** `python3 -m she_film.render_3min`, with
  `--4k` for the upscale pass and `--upscale-only --4k` to upscale an
  existing approved master without rerendering scenes.

Read [docs/PIPELINE.md](docs/PIPELINE.md) before a long render. It explains
chunking, resume behaviour, worker counts and verification, so a disconnected
session never means starting again.

## Repository map

| Path | What lives there |
| --- | --- |
| `she_film/` | The compositor: actors, frame composition, clock, water, grade, outro, renderer |
| `assets/blender_clean/` | Cleaned hero sprites: pagoda mushroom, pines, dinosaurs |
| `assets/teaser_stills/` | Teaser stills used in this README |
| `assets/flow_aerials/` | Aerial video plates |
| `assets/screens/` | Screen imagery for the closing room |
| `blender_previews/` | Blender depth of field preview frames |
| `run_lightning_*.sh` | Cloud render entry points |
| `SHE_*.ipynb` | Colab render and experiment notebooks |
| `SHE_FINAL_ACHIEVEMENT_DOC.md` | Production achievement record |
| `SHE_RENDER_REVISION_NOTES.md` | Render revision notes |
| `docs/` | Planning, pipeline, sprites and QC guides |

## Documentation

- [Planning in stages](docs/PLANNING.md): the executive method, stage by
  stage, with inputs, outputs, gates and common failures.
- [Pipeline](docs/PIPELINE.md): how frames are composed, chunked, stitched
  and verified.
- [Sprites](docs/SPRITES.md): the updated sprite library and how each sprite
  earns its place in the frame.
- [Review and QC](docs/REVIEW_AND_QC.md): proof first workflow, locked and
  rejected decisions, and the artefact rejection standard.

## Credits

- Presented by Between The Notes Studio, podcast, film and music.
- Music by Drone Watch. Original sound by Atandra Chakraborty (Buro).
- A film by Sayan Bhattacharya.

## Status and licence

This is an active production repository. The film, music, sprites and code
remain the property of their creators unless a file states otherwise. Sprites
are shared here so other creators can study the method; ask before commercial
reuse. No clinical or therapeutic claim is made for the film. It is a work of
music and image, offered for calm attention.
