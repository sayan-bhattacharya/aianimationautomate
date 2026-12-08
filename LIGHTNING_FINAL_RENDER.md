# SHE final render on Lightning Studio

Use a fresh checkout of the final-render branch in the Studio terminal.

```bash
git clone --depth 1 --single-branch --branch codex/she-final-4k https://github.com/sayan-bhattacharya/aianimationautomate.git aianimationautomate-final
cd aianimationautomate-final
bash run_lightning_opencv_4k.sh --check
```

Open the contact sheet and five-second studio motion check under
`SHE_Film_4K_OpenCV/<commit>/` in the Studio file browser. The stills include the opening credits, rising sun, daylight, sunset, twilight, moonlight, the crimson return, and the teaser end credits.

```bash
bash run_lightning_opencv_4k.sh
```

The launcher writes its log and ten resumable chunks to that same commit-specific
directory. Run the same command after an interruption to resume. It produces
`she_full_song_master_4k.mp4`, a 3840 × 2160 upscale of the 1920 × 1080
compositor at 24 fps. The final checks require 10,680 picture frames and the
7:25 soundtrack. The 1080p master is also retained. Set
`SHE_RENDER_WORKERS=1` if your Studio runs low on memory.
