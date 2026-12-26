# Planning a film in stages: the SHE method

A film fails expensively when every decision is made at full scale. SHE was
made the other way: a sequence of small stages, each producing something a
human can look at, judge and lock, before the next stage spends time, money
or cloud credits. This document is the literature of that method. It is
written so another filmmaker, content creator or client team can run the same
stages on a completely different film.

## The executive principle

Treat the film as a portfolio of small verifiable tasks, not one heroic task.

- Every stage has an input, an output and a decision gate.
- The output is always watchable: a still, a proof clip, a contact strip, a
  review copy. Never only a promise.
- Approval locks a decision. Locked work is not reopened by later stages.
- Rejection is recorded with its reason, so the same artefact is never
  rebuilt by accident.
- Cost is estimated before a long job, from the last comparable job, and the
  estimate is stated up front.

This is how a one person studio can behave like a well run production: the
director, the artist, the programmer and the producer are the same person at
different hours, and the stage gates keep those roles honest with each other.

## The stages

### Stage 1: Witness and brief

**Purpose.** Say what the film is for, in one paragraph a stranger could
repeat back. For SHE: a full song visual film, calm coastal world, pagoda
mushrooms, dinosaurs, aurora, a quiet ending, presented by Between The Notes
Studio.

**Inputs.** The track, the intended audience, the delivery format, the
constraints that are not negotiable.

**Outputs.** A one page brief: runtime, format, frame rate, must have images,
must never happen list, credits wording.

**Gate.** The brief fits on one page and every later argument can be settled
by pointing at it.

**Common failure.** Starting with tools instead of intent, then discovering
the film has effects but no reason.

**In this repo.** The brief is visible in the credits, the 445 second frame
clock in `she_film/clock.py`, and the locked format: 1920x1080, 24 fps,
10,680 frames.

### Stage 2: Treatment and story beats

**Purpose.** Turn the track into beats. Each musical event that deserves a
visual answer gets one, and the rest of the film breathes.

**Inputs.** The brief, the audio, waveform and onset analysis.

**Outputs.** A beat map with timestamps: intro cards, first growth, pop
events near 1:51, aurora night, tree emergence, dinosaur caravan, closing
room of screens, credits.

**Gate.** Every beat can be named in five words and located to the second.

**Common failure.** Decorating every bar. The eye needs rest as much as the
ear does.

**In this repo.** Audio features are precomputed per frame
(`audio_features_24fps.npy`, `audio_features_meta.json`) so visual events can
be placed on musical events precisely, then judged by ear in proof clips.

### Stage 3: Asset and sprite planning

**Purpose.** Decide what the film is made of before composing anything.
Sprites are the cast. Each one needs a clean silhouette, correct scale, a
grounding point and a lighting behaviour.

**Inputs.** Beat map, reference images, generated or photographed source art.

**Outputs.** A cleaned sprite library with consistent naming, checked on
light and dark backgrounds. See [SPRITES.md](SPRITES.md).

**Gate.** Every sprite reads clearly at thumbnail size and at full frame,
with no holes, halos or leftover studio floor.

**Common failure.** Compositing with dirty cutouts, then spending the polish
budget hiding edges instead of improving the film.

**In this repo.** `assets/blender_clean/` holds the hero pagoda mushroom,
three pine variants and five dinosaurs, flood filled and feathered for dune
grounding.

### Stage 4: Scene decomposition

**Purpose.** Split the film into scenes that can be built, proofed and
rendered independently. A scene is a place, a light state and a small cast.

**Inputs.** Beat map, sprite library.

**Outputs.** Scene list with time ranges: sunrise growth, day coast, aurora
night, dawn return, forest and caravan, closing room.

**Gate.** Each scene can be rendered as a ten second proof without the rest
of the film existing.

**Common failure.** One monolithic timeline where a change at minute six
forces a rerender of minute one.

**In this repo.** `she_film/frame.py` composes a frame from plates, actors,
water and grade; `she_film/actors.py` carries mushroom, tree and dinosaur
behaviour; scenes are functions of time, so any range can be proofed alone.

### Stage 5: Proof clips

**Purpose.** Buy certainty cheaply. A proof clip is a short render of one
decision: an intro card, a ripple behaviour, an aurora border, a walk cycle.

**Inputs.** One open question, stated in one sentence.

**Outputs.** A clip of seven to sixteen seconds, a still, and a note naming
what to judge and the honest flaws already known.

**Gate.** The director can say lock, revise or reject from the clip alone.

**Common failure.** Proofing three changes at once, then not knowing which
one earned the approval.

**In this repo.** Proofs were delivered in numbered review packs with
meaningful filenames and timestamps, watched in order, judged in fragments.
The intro, ripples and aurora were locked this way. Two later experiments
were rejected this way, cheaply, before they could reach the master.

### Stage 6: Review gates and locked decisions

**Purpose.** Convert taste into a written record. Locked means locked.

**Inputs.** Proof clips, director verdicts.

**Outputs.** A decision log: locked, rejected with reason, pending.

**Gate.** No locked item is silently altered by a later pass, and no rejected
approach returns without new evidence.

**Common failure.** Endless reopening, where the film is always almost
finished and the render budget quietly doubles.

**In this repo.** See [REVIEW_AND_QC.md](REVIEW_AND_QC.md) for the standard,
including the artefact rejection rule: a treatment that ghosts, halos or
slides is out, however clever it is.

### Stage 7: Chunked render

**Purpose.** Render the full film in pieces that survive interruption.

**Inputs.** Locked scenes, verified format, cost estimate stated up front.

**Outputs.** Ten chunks of about 45 seconds, each validated, then stitched
into one master with the original audio.

**Gate.** Frame count, duration and audio match the brief exactly:
10,680 frames, 445.000 seconds.

**Common failure.** One long render that dies at 90 percent and teaches
nobody anything except patience.

**In this repo.** The Lightning release script renders resumable chunks,
reuses validated chunks on rerun, and verifies with ffprobe and SHA-256.
Measured rate on the release render was about 2.1 frames per second
aggregate, so the full film is an 84 minute class job, estimated before it
starts, not discovered during it.

### Stage 8: Polish passes

**Purpose.** Improve only what review actually flagged, one pass per theme:
cleanliness, light, reflection strength, motion calm.

**Inputs.** Director notes with timestamps, screenshot evidence.

**Outputs.** A new versioned master and a glitch audit: what was wrong, the
measured cause, what changed.

**Gate.** The new version is measurably cleaner: for SHE, luminance checks
proved one pass had gone dull, and the next pass restored clean original
pixels with only a gentle lift.

**Common failure.** Polishing by adding. Often the correct polish is
removing a treatment that made objects noisy. Clean, neat, understandable
objects beat noisy realism.

**In this repo.** Versioned masters and review copies, each with frame exact
timeline and copied original audio, so versions can be compared honestly.

### Stage 9: QC and verification

**Purpose.** Prove the file is what the brief promised.

**Inputs.** Candidate master.

**Outputs.** ffprobe record, frame count, duration, checksum, spot frames at
every locked moment and every segment boundary.

**Gate.** Numbers match, boundaries are seamless, credits are correct.

**Common failure.** Trusting the render log. The file is the truth; measure
the file.

**In this repo.** Verification details are in [PIPELINE.md](PIPELINE.md).

### Stage 10: Delivery and upload preparation

**Purpose.** Package the film for its audience while approval is fresh.

**Inputs.** Approved master, thumbnail variants, title, description, credits,
tags, chapters.

**Outputs.** Upload pack, thumbnail at 1920x1080 and 1280x720, 4K upscale of
the approved master if required, nothing uploaded without explicit approval.

**Gate.** The director approves the exact file and the exact words.

**Common failure.** Uploading the wrong version at midnight. Versioned
filenames and checksums prevent it.

**In this repo.** Thumbnails carry the studio logo above the studio name and
the same typography as the end credits, so the public face and the film
agree with each other.

## Cost and credit awareness

Cloud rendering is a budget, not a mood. The method:

1. Estimate from the last comparable job, in minutes and credits, before
   starting.
2. Proof at 1080p, approve at 1080p, upscale at the end. Never pay 4K prices
   to discover a 1080p problem.
3. Render in chunks so an interruption costs one chunk, not the film.
4. Pause or sleep the machine the moment a verified local copy exists.
5. Record the balance before and after, so the next estimate is better.

## A one page checklist for your own film

- [ ] Brief on one page, format and credits locked
- [ ] Beat map with timestamps
- [ ] Sprite library cleaned and checked on light and dark
- [ ] Scenes decomposed into proofable ranges
- [ ] One proof clip per open question
- [ ] Decision log: locked, rejected, pending
- [ ] Render estimate stated before the long job
- [ ] Chunked render with validation and resume
- [ ] Polish passes with a measured glitch audit
- [ ] ffprobe, frame count, checksum, spot frames
- [ ] Upload pack approved as exact file and exact words

Run these stages in order and the film stops being a gamble. It becomes a
series of small, watchable decisions, each one earning the next.
