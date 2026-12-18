# C++ shadow study (non-release branch)

This branch is a sandbox for a possible C++/OpenCV shadow pass. It is deliberately
separate from `codex/she-growth-proof`; the approved Python compositor remains the
release source until a visual A/B proves an improvement.

## What is already working

`she_film/mushroom_shadows.py` projects each mushroom alpha matte onto the visible
dune with a light-dependent affine transform, contact sharpening, distance blur,
ridge masking, and day/night tinting. Trees and dinosaurs use the same celestial
light direction but separate soft contact shadows. The current branch should not be
replaced by a faster-looking pass that changes the established silhouettes.

## Proposed C++ pass

1. Port only the hot shadow kernels, not the whole Python compositor:
   - affine alpha projection (`warpAffine`);
   - contact/penumbra blur;
   - ridge visibility mask and premultiplied tint/composite.
2. Expose a small `pybind11` module accepting contiguous `float32`/`uint8` arrays.
3. Keep Python responsible for timing, lifecycle, assets, and final frame ordering.
4. Add a deterministic A/B switch (`SHE_SHADOW_BACKEND=python|cpp`) and compare
   frame hashes plus a visual contact sheet before enabling C++.

OpenCV's `cv::parallel_for_` is appropriate for independent rows/tiles, but the
project's 4-core laptop should start with two stripes, not unrestricted threading.
OpenCV `UMat`/OpenCL is optional and must be benchmarked end-to-end; moving a
single small matte to a GPU can cost more than the operation itself.

## Aesthetic target

The C++ pass should preserve the existing grounding while adding only:

- a narrow, crisp contact core at the root;
- a low-opacity penumbra that lengthens as the sun drops;
- a very subtle warm/cool light tint tied to the active celestial body;
- temporal phase stability (no frame-to-frame shimmer or shadow swimming).

No blur, dithering, or edge displacement is allowed to move the mushroom root or
change the approved growth timing.

## Experiment and ETA

- C++ kernel prototype + pybind11 wiring: 2–4 hours.
- A/B validation on representative dawn, daylight, saucer-growth, dinosaur, and
  studio-screen frames: 45–90 minutes.
- If the A/B is visually better and faster, integration and regression checks:
  1–2 hours.
- Lightning short preview (affected windows, 1080p plus 4K upscale): about
  60–90 minutes after the branch is pushed.
- Full Lightning 4K render remains the final step and is not blocked by this
  exploratory branch.

The C++ route is therefore a same-day experiment, not a reason to delay the
approved full render unless the A/B shows a clear, repeatable improvement.
