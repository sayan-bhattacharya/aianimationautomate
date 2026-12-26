# Sprites: the cast of SHE

A sprite is a cleaned image of one actor or plant, with a transparent
background, ready to be placed, lit, shadowed and reflected by the
compositor. In SHE the sprites are the cast, and most of the film's quality
was decided here, before a single frame was composed. This document explains
the updated library and the standard each sprite must meet.

## The library

Cleaned hero sprites live in `assets/blender_clean/`:

| Sprite | Role in the film |
| --- | --- |
| `hero_pagoda_mushroom_master.png` | The tiered pagoda mushroom, hero of the sunrise growth |
| `pine_fuller_warm.png` | Pine tree, warm light variant |
| `pine_fuller_deep.png` | Pine tree, deep shade variant |
| `pine_fuller_cool.png` | Pine tree, cool night variant |
| `pokemon_sauropod.png` | Long neck sauropod, caravan leader |
| `pokemon_hadrosaur.png` | Hadrosaur, second dinosaur of the caravan |
| `pokemon_ankylosaur.png` | Ankylosaur, armoured third dinosaur |
| `pokemon_raptor.png` | Raptor |
| `pokemon_pterodactyl.png` | Flying reptile crossing the sky |

Supporting assets: teaser stills in `assets/teaser_stills/`, aerial plates in
`assets/flow_aerials/`, screen imagery in `assets/screens/`, the studio logo
in `assets/logo-circle.png`.

## How a sprite is made

1. **Source art.** Generated or painted at higher resolution than its largest
   on screen size, with the whole subject in frame and margin around it.
2. **Cutout.** Exterior border flood fill removes the background. The rule is
   strict: zero interior transparent holes. A hole inside a dinosaur becomes
   a window to the sky, and the audience sees it instantly.
3. **Floor stripping.** Dark studio floor pads under botanical plates are
   removed and the base feathered, so roots meet dune sand without a visible
   plinth.
4. **Edge check.** The sprite is inspected on light sky, dark night and
   mid tone dune. Halos that hide on one background confess on another.
5. **Grounding.** Each sprite gets a ground contact point. Shadows project
   from that point, reflections mirror from it, and growth scales around it.
   Placement, scale and timing are then fixed by the scene, so botanical and
   character integrity survive every later polish pass.

## Integrity rules

- **Botanical integrity.** Mushroom tiers, stem and roots keep their
  proportions at every growth stage. Relighting may warm a cap or deepen a
  tier shadow, and it may never move a stand, bend a stem or invent geometry
  the sprite does not have.
- **Character integrity.** A dinosaur walk cycle must keep neck length and
  head pose stable. If a cycle rotates the head unnaturally, the fix belongs
  at the source cycle, in span selection and frame alignment, not in image
  space patching that ghosts.
- **Clean over noisy.** A sprite treatment that adds texture breakup,
  dullness or vibration is rejected even if it looks more realistic in a
  still. Objects must stay neat, clean and understandable in motion.
- **Light carried through.** Key light, shade fill, rim and reflection agree
  on one sun and one moon. A sprite lit from the left in a scene lit from
  the right breaks the world quietly and completely.

## Variants instead of filters

The three pine variants exist because relighting one sprite into every light
state produces mud. Warm, deep and cool variants are prepared as art, then
selected by scene. The same principle applies anywhere a filter would have
to work too hard: prepare the variant, keep the composite honest.

## Using these sprites to learn

The sprites are shared in this repository so other creators can study the
method: cutout quality, grounding, variant preparation and scene integration.
Study them, proof with them, learn the staging. For commercial reuse of the
film, music or sprite art, ask Between The Notes Studio first. Credit is
appreciated in every case: SHE, presented by Between The Notes Studio, music
by Drone Watch, a film by Sayan Bhattacharya.

## Adding a new sprite

- [ ] Source art larger than largest on screen size, subject fully in frame
- [ ] Exterior flood fill cutout, zero interior holes
- [ ] Floor pad stripped, base feathered
- [ ] Checked on light, dark and mid tone backgrounds
- [ ] Ground contact point defined, shadow and reflection tested
- [ ] Variants prepared for each light state it will appear in
- [ ] Proof clip in scene, judged in motion, locked or rejected with reason
