# Review and QC: proof first, lock decisions, reject artefacts

Quality in SHE was not achieved by rendering harder. It was achieved by
reviewing earlier, in smaller pieces, with written verdicts. This document
is the standard, written so a client can see exactly how their film would be
protected, and a creator can adopt the same discipline.

## The proof first workflow

1. **One question per proof.** An intro card, a ripple behaviour, an aurora
   border, a walk cycle. Never three changes in one clip.
2. **Short and watchable.** Seven to sixteen seconds, original audio, full
   resolution where the decision needs it.
3. **Named and numbered.** Review packs are delivered in watch order with
   meaningful filenames and timestamps, for example
   `03_SHE_Pop-Ripples-v2_1m48-1m55.mp4`, with a readme stating what to judge.
4. **Honest flaws stated up front.** The maker names the known weakness
   before the director finds it. Trust is a production asset.
5. **Verdict in fragments is fine.** Lock, revise, reject, with a timestamp.
   The system turns fragments into a decision log.

## Locked and rejected

Every reviewed item ends in one of three states:

| State | Meaning | Example from SHE |
| --- | --- | --- |
| Locked | Approved, not reopened by later passes | Intro cards, water ripples at the pops, aurora sky |
| Rejected | Recorded with reason, does not return without new evidence | Drawn ripple rings, image space head stabilisation |
| Pending | Awaiting verdict, blocks only its own stage | Thumbnail variant choice |

The log is what allows a full render to be a formality. By the time the
expensive job starts, every visible decision inside it has already been seen
and approved at proof scale.

## The artefact rejection standard

A treatment is rejected, however clever, if it produces any of these:

- Ghosting or double images around a moving subject.
- Halos against sky, sun or water.
- Sliding or swimming where a surface should be still.
- Shadow arriving before its object, or jumping at a segment boundary.
- Vibration in objects that should be calm, especially in daylight.
- Dullness or noise that makes objects harder to read.

The positive standard is equally explicit: **clean, neat, understandable
objects, with light carried through the whole form, in a world that agrees
with itself.** Realism that costs readability is not realism. It is noise
wearing a costume.

Two real examples shaped this standard. Ripples drawn as rings on the water
were rejected as out of style; ripples rebuilt as surface displacement, so
reflections bend as the wavefront passes, were locked. A dinosaur head
stabilised in image space stopped rotating and started ghosting; it was
rejected, and the film kept the original sprite way until a clean source fix
exists. Both rejections cost a proof clip. Either one inside a full render
would have cost the render.

## The glitch audit

When a director reports a problem, the response is measurement before
opinion:

1. Compare the flagged version against the previous version and the original
   master at the flagged timestamps.
2. Quantify where possible: luminance for dullness, frame differences for
   vibration, boundary frames for jumps.
3. Name the cause in one sentence: relight mask flicker, crossfade shadow,
   reflection strength competing with the moon.
4. Fix by the smallest change that removes the cause, often by restoring
   clean original pixels.
5. Re-measure and report the numbers with the new version.

A polish pass that cannot state its before and after numbers has not
finished.

## QC checklist for every master

- [ ] 1920x1080, 24 fps, 10,680 frames, 445.000 seconds, verified by ffprobe
- [ ] Original audio copied unchanged, sync judged by ear at musical events
- [ ] Spot frames at intro, growth, pops, aurora, tree, caravan, closing
      room and credits
- [ ] Every segment boundary checked on both sides
- [ ] Locked items present exactly as approved, rejected items absent
- [ ] Credits wording correct: Between The Notes Studio, Drone Watch,
      Atandra Chakraborty, Sayan Bhattacharya
- [ ] SHA-256 recorded, versioned filename, review copy delivered
- [ ] Nothing uploaded, pushed or published without explicit approval

## Why clients should care

This workflow converts the two classic film risks into small, priced
decisions. Creative risk is retired at proof scale, where a change costs
minutes. Technical risk is retired by chunking and verification, where a
failure costs one chunk and a checksum. What remains for the full render is
execution, and execution with locked decisions is the calmest part of the
whole production. That calm is the product.
