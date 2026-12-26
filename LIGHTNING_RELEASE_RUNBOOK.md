# SHE polished master — Lightning Studio handoff

This is the release path for the approved Python/OpenCV compositor. The C++
shadow study is intentionally separate and is not part of this render.

## Lightning Studio terminal

```bash
cd /teamspace/studios/this_studio
git clone --depth 1 --single-branch \
  --branch codex/she-lightning-release \
  https://github.com/sayan-bhattacharya/aianimationautomate.git \
  aianimationautomate-release
cd aianimationautomate-release
bash run_lightning_release.sh
```

The script first runs the preflight stills and studio-motion check, then renders
the full 445-second film in resumable 45-second chunks and creates the 4K master.
It verifies the output with `ffprobe` and writes:

```text
/teamspace/studios/this_studio/SHE_Film_4K_OpenCV/<commit>/
  she_full_song_master_4k.mp4
  she_full_song_master_4k.sha256
  final_master_ffprobe.json
  RENDER_COMPLETE.txt
```

The compositor is the established Python path: all tracked mushroom, tree,
dinosaur, Buddha-screen, reflection, lighting, and credit assets are included in
the public repository. FFmpeg is already used for frame piping, chunk encoding,
stitching, AAC audio, and the 4K Lanczos upscale. A T4 does not accelerate this
OpenCV compositor directly; use `SHE_RENDER_WORKERS=2` on Studio and reduce to 1
only if memory pressure appears.

If the terminal disconnects, rerun `bash run_lightning_release.sh`; completed
chunks are validated and reused.

## Download to Windows after completion

Lightning does not automatically mount its Studio filesystem into the local
Windows drive. Download the exact master from the Studio file browser, or use
the Studio SSH/SCP target shown in the SSH panel:

```powershell
scp <studio-target>:/teamspace/studios/this_studio/SHE_Film_4K_OpenCV/<commit>/she_full_song_master_4k.mp4 `
  'E:\betweenthenotes\She\she_full_song_master_4k_polished.mp4'
```

Or use the checked-in helper after replacing the Studio SSH target:

```powershell
.\pull_lightning_master.ps1 -SshTarget '<studio-target>' -Commit '<commit>'
```

Then verify locally:

```powershell
ffprobe -v error -show_entries stream=codec_type,width,height,avg_frame_rate,nb_frames,duration `
  -of json 'E:\betweenthenotes\She\she_full_song_master_4k_polished.mp4'
```

This explicit transfer is required because the Lightning host and SSH target are
session-specific; no fixed automatic download endpoint can be safely committed.
