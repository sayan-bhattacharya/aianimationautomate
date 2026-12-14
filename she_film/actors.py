"""Stars, snow, the craft, the mushroom. Each one is a paste, not a redraw."""
import math
import cv2
import numpy as np

from she_film import mirage, mushroom_shadows
from she_film.clock import (
    FIR_EMERGENCE_END,
    FIR_EMERGENCE_START,
    HEIGHT,
    HORIZON,
    WIDTH,
    crimson,
    herd,
    lerp,
    moon,
    smooth,
    sky_weights,
    sun,
)

PTERO_WING_CYCLE_START = 126
PTERO_WING_CYCLE_END = 158  # exclusive: 32-frame, 1.33s full flap with matching wing pose

# Visually matched walking spans, selected away from the source clips' abrupt
# first/last poses. End indices are exclusive.
DINO_WALK_CYCLES = {0: (122, 191), 1: (85, 158), 2: (0, 48), 3: (37, 153)}


def _dino_walk_frame(anim, dino_id, t):
    if anim is None or anim.n_frames == 0:
        return None
    start, end = DINO_WALK_CYCLES.get(dino_id, (0, anim.n_frames))
    end = min(end, anim.n_frames)
    frames = anim.frames[start:end]
    if len(frames) < 2:
        return frames[0] if frames else anim.get_frame(t)
    # Start motion when the off-screen procession begins entering at 232s.
    # The frame-edge fade therefore reveals a walk already in progress.
    pos = (max(0.0, t - 232.0) * 24.0) % len(frames)
    i = int(pos)
    frac = pos - i
    nxt = (i + 1) % len(frames)
    current = frames[i] * (1.0 - frac) + frames[nxt] * frac
    return current.astype(np.float32, copy=False)


def _edge_presence(x, sprite_width):
    """Ease sprites in/out over one sprite-width as they cross the frame edge."""
    half = sprite_width * 0.5
    if x < half:
        return smooth((x + half) / max(1.0, sprite_width))
    if x > WIDTH - half:
        return smooth((WIDTH + half - x) / max(1.0, sprite_width))
    return 1.0


def pterodactyl_loop_frames(anim_ptero):
    """Return the visually matched, single wingbeat segment from the Flow clip."""
    if anim_ptero is None or anim_ptero.n_frames < PTERO_WING_CYCLE_END:
        return None
    return anim_ptero.frames[PTERO_WING_CYCLE_START:PTERO_WING_CYCLE_END]


def _pterodactyl_frame(anim_ptero, t):
    cycle = pterodactyl_loop_frames(anim_ptero)
    if cycle is None:
        return anim_ptero.get_frame(t) if anim_ptero is not None else None
    # Phase from flight entrance, not song time, so every pass starts consistently.
    frame_index = int(round(max(0.0, t - 242.0) * anim_ptero.fps)) % len(cycle)
    return cycle[frame_index]


def _celestial_shadow(x, t, scale=1.0):
    """Approximate ground-shadow direction from the active sun or moon."""
    day, warm, night = sky_weights(t)
    candidates = []
    sun_body = sun(t)
    if sun_body is not None:
        energy = day * smooth((sun_body[1] + 12.0) / 30.0)
        if energy > 0.03:
            candidates.append((energy, sun_body, (27, 24, 19)))
    moon_body = moon(t)
    if moon_body is not None:
        energy = night * 0.58 * smooth((moon_body[1] + 12.0) / 30.0)
        if energy > 0.03:
            candidates.append((energy, moon_body, (15, 21, 32)))
    if candidates:
        energy, body, color = max(candidates, key=lambda item: item[0])
        side = 1 if x >= body[0] else -1
        low_sun_stretch = 1.0 + 0.35 * (1.0 - min(1.0, max(0.0, body[1] / 420.0)))
        dx = int(side * (15.0 + 28.0 * energy) * low_sun_stretch * scale)
        return dx, int((4.0 + 8.0 * energy) * scale), color
    return 0, int(3.0 * scale), (20, 22, 28)


def over(frame, sprite, x, y, alpha=1.0):
    """sprite is float32 RGBA. Color is 0-255. Alpha is 0-1."""
    if sprite is None or alpha < 0.004:
        return
    sh, sw = sprite.shape[:2]
    x0, y0 = int(x), int(y)
    sx0 = 0 if x0 >= 0 else -x0
    sy0 = 0 if y0 >= 0 else -y0
    dx0, dy0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(WIDTH, x0 + sw), min(HEIGHT, y0 + sh)
    if x1 <= dx0 or y1 <= dy0:
        return
    crop = sprite[sy0: sy0 + (y1 - dy0), sx0: sx0 + (x1 - dx0)]
    a = crop[:, :, 3:4] * alpha
    dst = frame[dy0:y1, dx0:x1]
    dst += (crop[:, :, :3] - dst) * a


def _water_wave_refraction(reflection, t, anchor_x, wave_factor, audio_feats, phase=0.0, parallax=1.0):
    """Break a mirrored actor silhouette along moving, music-responsive wavelets following wave crests and troughs with depth parallax."""
    if reflection is None or wave_factor < 0.01:
        return reflection
    h, w = reflection.shape[:2]
    energy = mirage.music_energy(audio_feats, t)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    depth = np.clip(yy / max(1.0, h - 1.0), 0.0, 1.0)
    # Dynamic wave velocity: higher initially, slowing smoothly to stillness as Tanpura drone swells
    speed_factor = max(0.12, wave_factor)
    t_wave_x = float(t) * (3.1 * speed_factor + 0.3)
    t_wave_y = float(t) * (2.4 * speed_factor + 0.3)
    phase_x = yy * 0.16 + xx * 0.024 + t_wave_x + anchor_x * 0.007 + phase
    phase_y = xx * 0.032 - t_wave_y + yy * 0.08 + phase
    # Parallax displacement: closer objects displace more vigorously than distant ones
    dx = wave_factor * parallax * (4.8 + 4.2 * energy) * (0.35 + 0.65 * depth) * np.sin(phase_x)
    dy = wave_factor * parallax * (3.4 + 2.8 * energy) * (0.25 + 0.75 * depth) * np.cos(phase_y)
    map_x = np.clip(xx - dx, 0, w - 1).astype(np.float32)
    map_y = np.clip(yy + dy, 0, h - 1).astype(np.float32)
    out = cv2.remap(reflection, map_x, map_y, cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    # Crest break lines: crests shimmer and break naturally along wave ridges
    crest = np.abs(np.sin(phase_x * 0.75))
    out[:, :, 3] *= 1.0 - wave_factor * (0.08 + 0.12 * energy) * crest
    return out


def _aurora_field(t, night, sh, sw):
    """Compute lighter, ethereal RGB northern-lights curtain field at quarter-res."""
    sky_h = HORIZON - 12
    xs = np.linspace(0.0, WIDTH, sw, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, sky_h, sh, dtype=np.float32)[:, None]

    wave1 = np.sin(xs * 0.0045 - t * 0.48 + 0.6 * np.sin(xs * 0.002 + t * 0.18))
    wave2 = np.cos(xs * 0.0072 + t * 0.62)
    curtain_y = sky_h * (0.34 + 0.14 * wave1 + 0.07 * wave2)
    band_spread = 52.0 + 18.0 * np.sin(xs * 0.003 - t * 0.31)
    dy = ys - curtain_y
    upward = np.where(dy < 0.0, np.exp(-0.5 * (dy / band_spread) ** 2), np.exp(-0.5 * (dy / (band_spread * 0.35)) ** 2))

    # True RGB aurora palette: emerald-teal -> cyan -> soft violet
    stage_p = 0.5 + 0.5 * math.sin(t * 0.085)
    col_emerald = np.array([58.0, 215.0, 130.0], dtype=np.float32)
    col_cyan = np.array([58.0, 185.0, 225.0], dtype=np.float32)
    col_violet = np.array([162.0, 82.0, 205.0], dtype=np.float32)
    ribbon_mix = (0.5 + 0.5 * np.sin(xs * 0.004 - t * 0.35))[:, :, None]
    aurora_col = (
        col_emerald[None, None, :] * (1.0 - stage_p) * (1.0 - ribbon_mix * 0.5)
        + col_cyan[None, None, :] * (0.45 + 0.35 * ribbon_mix)
        + col_violet[None, None, :] * stage_p * 0.72
    )

    # Lighter, restrained intensity so the night sky stays serene
    intensity = upward * (0.08 + 0.08 * (0.5 + 0.5 * wave1)) * night
    return intensity[:, :, None] * aurora_col


def _aurora_timelapse(frame, t, night):
    """Light, ethereal northern-lights time-lapse ribbons flowing across the night sky."""
    if night < 0.06:
        return
    sky_h = HORIZON - 12
    step = 4
    aurora_q = _aurora_field(t, night, sky_h // step, WIDTH // step)
    aurora_full = cv2.resize(aurora_q, (WIDTH, sky_h), interpolation=cv2.INTER_LINEAR)
    frame[:sky_h] = np.clip(frame[:sky_h] + aurora_full, 0.0, 255.0)


def aurora_reflect(frame, t, night, stillness=0.0, audio_feats=None, moon_body=None):
    """Render a mild, wavy reflection of the northern lights modulated by
    audio transients and the moon's ray-traced reflection column."""
    if night < 0.06:
        return
    sky_h = HORIZON - 12
    water_h = HEIGHT - HORIZON
    step = 4
    sh, sw = sky_h // step, WIDTH // step
    wh = water_h // step
    aurora_q = _aurora_field(t, night, sh, sw)

    # Flip sky aurora vertically and stretch smoothly across the water surface
    flipped = cv2.resize(aurora_q[::-1], (sw, wh), interpolation=cv2.INTER_LINEAR)
    fade = np.linspace(0.46, 0.03, wh, dtype=np.float32)[:, None, None]
    flipped *= fade

    # Wavy ocean refraction (stays gently wavy even in stillness, stronger when waves are active)
    wave_factor = max(0.22, 1.0 - 0.78 * float(stillness))
    yy, xx = np.mgrid[0:wh, 0:sw].astype(np.float32)
    ripple_x = (
        4.2 * np.sin(yy * 0.36 + t * 2.4 + xx * 0.04)
        + 2.4 * np.cos(yy * 0.72 - t * 3.3)
    ) * wave_factor
    ripple_y = 1.4 * np.sin(xx * 0.08 + t * 1.9 + yy * 0.25) * wave_factor
    map_x = np.clip(xx + ripple_x, 0, sw - 1).astype(np.float32)
    map_y = np.clip(yy + ripple_y, 0, wh - 1).astype(np.float32)
    wavy_q = cv2.remap(flipped, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    # Modulate intensity with musical note transients (matching water.py) & moon ray-traced path
    note_energy = 0.0
    if audio_feats is not None and len(audio_feats) > 0:
        f_idx = min(len(audio_feats) - 1, max(0, int(t * 24.0)))
        note_energy = float(audio_feats[f_idx, 9] * 0.70 + audio_feats[f_idx, 5] * 0.30)
    transient_mod = 0.62 + 0.58 * float(np.clip(note_energy, 0.0, 1.0))

    ray_mod = 1.0
    if moon_body is not None:
        mx_q = float(moon_body[0]) / step
        col_w = (55.0 + 165.0 * (yy / max(1.0, float(wh)))) / step
        moon_vis = float(smooth((moon_body[1] + 16.0) / 30.0))
        moon_col = np.exp(-0.5 * ((xx - mx_q) / np.maximum(1.0, col_w)) ** 2) * moon_vis
        ray_mod = (1.0 + 0.50 * moon_col)[:, :, None]

    wavy_q *= transient_mod * ray_mod
    wavy_full = cv2.resize(wavy_q, (WIDTH, water_h), interpolation=cv2.INTER_LINEAR)
    frame[HORIZON:] = np.clip(frame[HORIZON:] + wavy_full * 0.62, 0.0, 255.0)


def stars(frame, plates, t, night, moon_body):
    """Exaggerated time-lapse star sheet + northern lights flowing across night stages."""
    if night < 0.08:
        return
    _aurora_timelapse(frame, t, night)
    xs0, ys0, mag, phase = plates["stars"]
    # Exaggerated time-lapse rotation/drift of the entire star sheet across the heavens
    cx, cy = WIDTH * 0.5, -260.0
    theta = (t - 120.0) * 0.022
    ct, st = math.cos(theta), math.sin(theta)
    dx0, dy0 = xs0 - cx, ys0 - cy
    xs = (cx + dx0 * ct - dy0 * st) % WIDTH
    ys = (cy + dx0 * st + dy0 * ct) % (HORIZON - 8)

    twinkle = 0.62 + 0.38 * np.sin(t * 1.9 + phase)
    wash = night
    if moon_body is not None:
        mx, alt = moon_body
        my = HORIZON - alt
        dist = np.hypot(xs - mx, ys - my)
        local = np.exp(-0.5 * (dist / 220.0) ** 2)
        height = min(1.0, max(0.0, alt / 280.0))
        wash = night * (1.0 - 0.42 * height) * (1.0 - 0.72 * local)
        twinkle = 0.78 + (0.22 + 0.2 * (1.0 - height)) * np.sin(t * 1.9 + phase)
    alpha = np.clip(mag * twinkle * wash, 0, 1)
    keep = alpha > 0.08
    if not np.any(keep):
        return
    x = xs[keep].astype(np.int32)
    y = ys[keep].astype(np.int32)
    # Shift star-sheet tint across night stages (silver-blue -> sapphire -> aurora-cyan)
    stage = 0.5 + 0.5 * math.sin(t * 0.07)
    sheet_tint = np.array([
        0.92 + 0.08 * stage,
        0.92 + 0.06 * (1.0 - stage),
        0.98 - 0.10 * stage,
    ], dtype=np.float32)
    col = (214 + 38 * alpha[keep])[:, None] * sheet_tint
    frame[y, x] = frame[y, x] * (1.0 - alpha[keep][:, None]) + col * alpha[keep][:, None]


def snow(frame, plates, t, amount, moon_body, ship_body):
    if amount < 0.02:
        return
    xs, phase, speed, size = plates["flakes"]
    n = max(1, int(len(xs) * amount))
    y = ((phase[:n] + (t - 90.0) * speed[:n] * 0.045) % 1.0) * (HEIGHT + 40) - 20
    x = (xs[:n] + np.sin(t * 0.32 + phase[:n]) * 36.0) % WIDTH
    cool = np.array([226, 232, 240], dtype=np.float32)
    if moon_body is not None:
        cool = cool * 0.85 + np.array([180, 196, 220], dtype=np.float32) * 0.15
    warm = np.array([255, 214, 170], dtype=np.float32)
    xi = x.astype(np.int32)
    yi = np.clip(y.astype(np.int32), 0, HEIGHT - 1)
    color = np.broadcast_to(cool, (n, 3)).copy()
    if ship_body is not None:
        near = np.exp(-0.5 * ((x - ship_body[0]) / 180.0) ** 2) * ship_body[2]
        color = color * (1.0 - near[:, None]) + warm * near[:, None]
    a = (0.55 + 0.4 * amount) * np.clip(size[:n] / 1.4, 0.55, 1.0)
    paint = color * a[:, None]
    keep = (1.0 - a)[:, None]
    for dy, fade in ((0, 1.0), (2, 0.65), (4, 0.35)):
        yy = np.clip(yi + dy, 0, HEIGHT - 1)
        xx = xi
        frame[yy, xx] = frame[yy, xx] * (1.0 - a[:, None] * fade) + color * (a[:, None] * fade)


MUSHROOM_STANDS = [
    (340, 24.0, 0.75),   # Left shelf: smaller, set back
    (640, 20.0, 1.00),   # Mid-left hero: canonical mature scale
    (980, 28.0, 0.70),   # Center-right shelf: smaller, set back
    (1260, 50.0, 1.00),  # East hero: same canonical mature scale
    (1540, 54.0, 0.65),  # Far shelf: smallest through depth perspective
]
MUSHROOM_HOLD_INDICES = (2, 3)  # Both Stand 2 and Stand 3 (4th mushroom) reach mature size and hold permanently
MUSHROOM_GROWTH_SECONDS = 8.0
MUSHROOM2_DECAY_HOLD_END = 12.0
MUSHROOM2_DECAY_END = 20.0
MUSHROOM2_FINAL_DECAY_SCALE = 0.68


def mushroom_target_frame(growth_sprite, age):
    """Use the Scene 1 growth sequence, then hold its exact terminal mature frame."""
    if growth_sprite is None or growth_sprite.n_frames == 0:
        return None
    if age < MUSHROOM_GROWTH_SECONDS:
        return growth_sprite.get_frame(age, loop=False)
    return growth_sprite.frames[-1]


def mushroom2_lifecycle_frame(plates, age):
    """Hold Mushroom 2 at maturity, then visibly shrink and wither in place."""
    growth = plates.get("anim_mushroom_growth")
    if growth is None or not growth.n_frames:
        return None, 1.0
    if age < MUSHROOM_GROWTH_SECONDS:
        return growth.get_frame(age, loop=False), 1.0
    mature = growth.frames[-1]
    if age <= MUSHROOM2_DECAY_HOLD_END:
        return mature, 1.0

    p = smooth((age - MUSHROOM2_DECAY_HOLD_END) /
               (MUSHROOM2_DECAY_END - MUSHROOM2_DECAY_HOLD_END))
    decayed = mature.astype(np.float32).copy()
    rgb = decayed[:, :, :3]
    luminance = np.mean(rgb, axis=2, keepdims=True)
    rgb = (rgb * (1.0 - 0.38 * p) + luminance * (0.38 * p)) * (1.0 - 0.12 * p)
    rgb += p * np.array([4.0, 1.5, -2.0], dtype=np.float32)
    decayed[:, :, :3] = np.clip(rgb, 0.0, 255.0)
    # Crown-first loss of opacity suggests withering; roots remain present and grounded.
    crown_to_root = np.linspace(0.90, 0.10, decayed.shape[0], dtype=np.float32)[:, None]
    decayed[:, :, 3] *= 1.0 - p * crown_to_root
    decay_scale = 1.0 - (1.0 - MUSHROOM2_FINAL_DECAY_SCALE) * p
    return decayed, decay_scale


# Backward compatibility alias
mushroom3_target_frame = mushroom_target_frame
MUSHROOM3_TARGET_INDEX = 2


def _drone_swell_strength(audio_feats, t):
    """Smooth 3-second drone/bass swell envelope (0..1) with zero frame jitter."""
    if audio_feats is None or len(audio_feats) == 0:
        return 0.0
    center = min(len(audio_feats) - 1, max(0, int(float(t) * 24.0)))
    lo, hi = max(0, center - 36), min(len(audio_feats), center + 37)
    seg = audio_feats[lo:hi]
    drone = float(np.mean(seg[:, 0] * 0.55 + seg[:, 3] * 0.45))
    return float(np.clip((drone - 0.06) / 0.52, 0.0, 1.0))


def _parasympathetic_swell_mod(t, audio_feats=None):
    """Restrained, phrase-led mushroom breathing driven by the low drone bed."""
    swell_drive = _drone_swell_strength(audio_feats, t)
    h_audio = 0.96 + 0.04 * swell_drive
    w_audio = 0.985 + 0.015 * swell_drive

    if 113.0 <= t <= 125.0:
        if t < 121.5:
            p = smooth((t - 113.0) / 8.5)
            h_explicit = 1.0 - 0.06 * p
            w_explicit = 1.0 - 0.02 * p
        else:
            r = smooth((t - 121.5) / 3.5)
            h_explicit = 0.94 + 0.06 * r
            w_explicit = 0.98 + 0.02 * r
        return min(h_audio, h_explicit), min(w_audio, w_explicit)

    return h_audio, w_audio


def _mushroom_material_pass(sprite, t, stand_index):
    """Add a restrained, deterministic cap relief pass for the daylight mushrooms.

    The source growth plates already carry the authored silhouette.  This pass only
    modulates the cap pixels with slow radial grooves and a warm rim lift so the
    small early stands read as dimensional objects instead of flat brown cutouts.
    It is deliberately procedural so every frame remains temporally consistent.
    """
    if sprite is None or sprite.size == 0 or t >= 128.0:
        return sprite
    out = sprite.astype(np.float32, copy=True)
    h, w = out.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    y = yy / max(1.0, float(h - 1))
    x = (xx - (w - 1) * 0.5) / max(1.0, float(w))
    # The upper 70% contains the stacked caps. Keep the stem/root untouched.
    cap = np.clip((0.76 - y) / 0.46, 0.0, 1.0)
    cap *= (out[:, :, 3] > 0.08).astype(np.float32)
    # Eight soft radial grooves, phase-shifted by stand, with a very slow drift.
    groove = 0.5 + 0.5 * np.sin(
        x * math.tau * 8.0 + y * 5.5 + t * 0.16 + stand_index * 0.9
    )
    relief = (groove - 0.5) * cap * 0.095
    out[:, :, 0] *= 1.0 + relief * 0.82
    out[:, :, 1] *= 1.0 + relief * 0.36
    out[:, :, 2] *= 1.0 - relief * 0.26
    # A narrow warm cap rim keeps the object seated in the dawn/daylight key.
    rim = np.exp(-((y - 0.53) / 0.055) ** 2) * cap
    out[:, :, :3] += rim[:, :, None] * np.array([7.0, 3.5, 0.5], np.float32)
    out[:, :, :3] = np.clip(out[:, :, :3], 0.0, 255.0)
    return out


def _organic_growth_motion(sprite, t, index, progress):
    """Give emerging trees a low-frequency, root-pinned growth shimmer.

    This replaces a hard matte pop with a slow wavy edge and a soft ordered
    dither.  It is intentionally sub-pixel and never changes the rooted contour.
    """
    if sprite is None or sprite.size == 0 or progress >= 0.995:
        return sprite
    h, w = sprite.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    v = np.clip(1.0 - yy / max(1.0, float(h - 1)), 0.0, 1.0)
    root_lock = np.clip((v - 0.10) / 0.36, 0.0, 1.0)
    amp = (1.0 - float(progress)) ** 0.65 * 1.65
    dx = amp * np.sin(yy * 0.052 + t * 1.35 + index * 1.7) * root_lock
    map_x = (xx - dx).astype(np.float32)
    out = cv2.remap(
        sprite, map_x, yy, cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0)
    )
    # Smooth, time-stable dither is confined to the silhouette edge.
    alpha = out[:, :, 3]
    edge = np.abs(cv2.Laplacian(alpha, cv2.CV_32F, ksize=3))
    edge = np.clip(edge / 255.0 * 2.2, 0.0, 1.0)
    grain = 0.5 + 0.5 * np.sin(
        xx * 0.16 + yy * 0.09 + t * 2.0 + index * 2.4
    )
    out[:, :, 3] *= 1.0 - edge * (0.025 + 0.045 * (1.0 - progress)) * (0.72 + 0.28 * grain)
    return out


def _get_active_mushroom_stands(plates, t):
    """
    Returns list of (scaled_frame, x, y, grow_scale, alpha_fade) for all active stands at time t.
    Uses Flow AI-generated green-screen timelapse for gradual natural growth,
    and the Flow AI-generated subtle living breathing/swaying loop for mature stands.
    """
    vs_growth = plates.get("anim_mushroom_growth")
    vs_idle = plates.get("anim_mushroom_idle")
    ground_profile = plates.get("ridge_surface_y")

    stands = []
    if vs_growth is None or vs_idle is None:
        stages = plates.get("life", [])
        if stages:
            spr = stages[min(len(stages) - 1, int(t * 0.1) % len(stages))]
            stands.append((spr, 640 - spr.shape[1] // 2, (HORIZON - 16) - spr.shape[0], 1.0, 1.0))
        return stands

    for stand_index, (x, t0, b_scale) in enumerate(MUSHROOM_STANDS):
        if t < t0:
            continue
        age = t - t0
        # Smooth scaling across the film to show growth throughout the video
        grow_scale = b_scale * (0.85 + 0.38 * min(1.0, max(0.0, (t - 25.0) / 75.0)))

        # Slower, gentle frequency with left-to-right passing wave effect across neighboring stands
        # Delay propagates from leftmost stand (x=340) to rightmost stand (x=1540)
        wave_delay = (x - 340.0) / 380.0
        
        if stand_index == 1:
            base_raw, decay_scale = mushroom2_lifecycle_frame(plates, age)
            grow_scale *= decay_scale
            base_fade = min(0.96, max(0.85, age / 0.8))
        elif age < MUSHROOM_GROWTH_SECONDS:
            base_raw = (mushroom_target_frame(vs_growth, age)
                        if stand_index in MUSHROOM_HOLD_INDICES
                        else vs_growth.get_frame(age, loop=False))
            base_fade = min(1.0, age / 0.8)
        elif stand_index in MUSHROOM_HOLD_INDICES:
            base_raw = mushroom_target_frame(vs_growth, age)
            base_fade = 1.0
        else:
            phase = (8.0 - wave_delay * 0.28 + max(0.0, age - 8.0) * 0.30) % 16.0
            idle_t = phase if phase <= 8.0 else 16.0 - phase
            base_raw = vs_idle.get_frame(idle_t, loop=False)
            base_fade = 1.0

        if 166.0 <= t <= 176.0:
            # Smoothly cross-dissolve from mature pose into Flow mushroom decay clip
            retract_p = smooth((t - 166.0) / 10.0)
            vs_decay = plates.get("flow_mushroom_decay_v2")
            d_raw = (vs_decay.get_frame(8.0 * retract_p, loop=False)
                     if vs_decay is not None
                     else vs_growth.get_frame(MUSHROOM_GROWTH_SECONDS * (1.0 - retract_p), loop=False))
            if base_raw is not None and d_raw is not None and t < 167.2:
                b_in = smooth((t - 166.0) / 1.2)
                raw = base_raw * (1.0 - b_in) + cv2.resize(d_raw, (base_raw.shape[1], base_raw.shape[0])) * b_in
            else:
                raw = d_raw
            a_fade = base_fade * (1.0 - smooth((t - 174.5) / 1.5))
        elif 400.0 <= t <= 416.0:
            # Returning bioluminescent mushrooms sprout via Flow clip, then dissolve into idle/hold
            sprout_p = smooth((t - 400.0) / 12.0)
            vs_sprout = plates.get("flow_mushroom_sprout_v2")
            s_raw = (vs_sprout.get_frame(8.0 * sprout_p, loop=False)
                     if vs_sprout is not None
                     else vs_growth.get_frame(MUSHROOM_GROWTH_SECONDS * sprout_p, loop=False))
            if base_raw is not None and s_raw is not None and t > 414.5:
                b_out = smooth((t - 414.5) / 1.5)
                raw = cv2.resize(s_raw, (base_raw.shape[1], base_raw.shape[0])) * (1.0 - b_out) + base_raw * b_out
            else:
                raw = s_raw
            a_fade = min(1.0, sprout_p * 3.0)
        else:
            raw = base_raw
            a_fade = base_fade

        if raw is None:
            continue

        # Firm stalk grounding: shift the frame content down so the stalk base touches the bottom edge
        a_raw = raw[..., 3]
        rows = np.where(a_raw.max(axis=1) > 0.15)[0]
        if len(rows):
            stalk_bot = rows[-1]
            shift_down = (raw.shape[0] - 1) - stalk_bot
            if shift_down > 0:
                M = np.float32([[1, 0, 0], [0, 1, shift_down]])
                raw = cv2.warpAffine(raw, M, (raw.shape[1], raw.shape[0]),
                                     borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))

        swell_h_mod, swell_w_mod = _parasympathetic_swell_mod(t, plates.get("audio_feats"))
        # Early daylight stands are intentionally a little taller and slimmer so
        # their scale sits inside the landscape instead of reading as saucers.
        early_shape = 1.0
        if t < 116.0:
            early_shape = 0.90 if stand_index in (0, 2, 3) else 0.86
        tw = max(16, int(raw.shape[1] * grow_scale * swell_w_mod * early_shape))
        th = max(16, int(raw.shape[0] * grow_scale * swell_h_mod * (1.07 if t < 116.0 else 1.0)))
        scaled = cv2.resize(raw, (tw, th), interpolation=cv2.INTER_LINEAR)
        scaled = _mushroom_material_pass(scaled, t, stand_index)

        # Soften the upper edge of tight source crops with a short optical
        # feather so the crown has no visible horizontal matte edge.
        if scaled[0, :, 3].max() > .1:
            crown_rows = max(3, round(th * .025))
            crown_fade = np.linspace(0, 1, crown_rows, dtype=np.float32)
            scaled[:crown_rows, :, 3] *= (crown_fade ** 2 * (3 - 2 * crown_fade))[:, None]

        # Optical Depth of Field & Atmospheric Perspective (Reverse-engineered from Flow reference):
        # Stand 3 is the primary in-focus hero focal point (pin-sharp); distant and near stands have progressive optical defocus and atmospheric haze.
        day, warm, night = sky_weights(t)
        sky_ambient = np.array([
            210.0 * day + 130.0 * warm + 38.0 * night,
            205.0 * day + 95.0 * warm + 26.0 * night,
            198.0 * day + 70.0 * warm + 20.0 * night
        ], dtype=np.float32)

        depth_profiles = {
            3: (0.0, 0.0),      # Hero stand (focal plane): pin-sharp focus, full punchy contrast
            0: (1.25, 0.04),    # Left foreground stand: subtle portrait optical softness
            1: (1.8, 0.12),     # Mid-ground stand: mild optical defocus & atmospheric softening
            2: (1.6, 0.16),     # Mid-distance stand: subtle depth defocus & atmospheric veil
            4: (2.8, 0.26),     # Far background stand: authentic aerial perspective & defocus
        }
        sigma, haze = depth_profiles.get(stand_index, (0.0, 0.0))

        if sigma > 0.1:
            ksize = int(round(sigma * 3)) * 2 + 1
            scaled[:, :, :3] = cv2.GaussianBlur(scaled[:, :, :3], (ksize, ksize), sigma)
            scaled[:, :, 3] = cv2.GaussianBlur(scaled[:, :, 3], (ksize, ksize), sigma)

        if haze > 0.01:
            scaled[:, :, :3] = scaled[:, :, :3] * (1.0 - haze) + sky_ambient * haze

        # Root each sprite on the visible, topmost land contour at its x.
        ground_y = HORIZON - 16
        if ground_profile is not None and 0 <= int(x) < len(ground_profile):
            ground_y = min(HORIZON - 1, max(0, int(ground_profile[int(x)]) + 8))

        top = ground_y - th

        # Seamless Root Integration into Beach Soil:
        # Match local time-of-day illumination dynamically to current sun/twilight/night state
        day, warm, night = sky_weights(t)
        dune_sand_color = np.array([
            186.0 * warm + 150.0 * day + 42.0 * night,
            96.0 * warm + 142.0 * day + 40.0 * night,
            64.0 * warm + 160.0 * day + 68.0 * night
        ], dtype=np.float32)

        # Seamless root embedding without empty pixels:
        # Softly blend root base tone into local dune sand where roots clasp the ground
        sand_encase_h = max(10, int(th * 0.16))
        sand_up = np.linspace(0.0, 0.72, sand_encase_h, dtype=np.float32)[:, None]
        stalk_mask = (scaled[th - sand_encase_h:th, :, 3:4] > 0.10).astype(np.float32)
        scaled[th - sand_encase_h:th, :, :3] += (dune_sand_color - scaled[th - sand_encase_h:th, :, :3]) * sand_up[:, :, None] * stalk_mask

        # Cool the baked warm cap colors with first-night moonlight. During
        # the crimson return, preserve the designed blue bioluminescence.
        if night > 0.0 and t < 400.0:
            moon_mix = min(1.0, night / .96)
            moon_grade = np.array([.72, .87, 1.08], dtype=np.float32)
            scaled[:, :, :3] *= 1.0 + (moon_grade - 1.0) * moon_mix
            np.minimum(scaled[:, :, :3], 255, out=scaled[:, :, :3])

        if t >= 400.0:
            # Bioluminescent celestial blue glow on returning mushrooms, modulated by musical phrasing
            return_progress = min(1.0, max(0.0, (t - 400.0) / 12.0))
            music_e = mirage.music_energy(plates.get("audio_feats"), t)
            cap_rows = int(th * 0.65)
            pulse = (0.68 + 0.24 * math.sin(t * 3.2 + wave_delay * 2.0)) * (0.85 + 0.35 * music_e)
            cap_mask = scaled[:cap_rows, :, 3] * np.linspace(1.0, 0.0, cap_rows, dtype=np.float32)[:, None]
            blue_lum = np.array([45.0, 175.0, 235.0], dtype=np.float32)  # cyan-blue radiance in RGB
            scaled[:cap_rows, :, :3] += blue_lum * (cap_mask[:, :, None] * 0.45 * pulse * return_progress)
            scaled[:, :, :3] = np.clip(scaled[:, :, :3], 0, 255)

        stands.append((scaled, x - tw // 2, top, grow_scale, a_fade, wave_delay, ground_y))

    return stands


def _clean_mushroom_sprite(sprite):
    # Clean baked-in flat studio pedestal/floor bar at bottom of mushroom sprite
    spr_clean = sprite.copy()
    sh_m, sw_m = spr_clean.shape[0], spr_clean.shape[1]
    # Strip flat low-saturation floor/pedestal pixels in bottom 14%
    pad_rows = max(8, int(sh_m * 0.14))
    sub_m = spr_clean[-pad_rows:, :, :]
    sat_m = np.max(sub_m[:, :, :3], axis=2) - np.min(sub_m[:, :, :3], axis=2)
    luma_m = 0.114 * sub_m[:, :, 2] + 0.587 * sub_m[:, :, 1] + 0.299 * sub_m[:, :, 0]
    is_pedestal = (sub_m[:, :, 3] < 0.78) | ((sat_m < 32.0) & (luma_m > 95.0))
    sub_m[is_pedestal, 3] = 0.0
    # Organic curved bottom fade (higher at outer edges, deeper in center) so no flat line ever appears
    cx_norm = np.abs(np.linspace(-1.0, 1.0, sw_m, dtype=np.float32))[None, :]
    feather_rows = max(6, int(sh_m * 0.08))
    ry_norm = np.linspace(0.0, 1.0, feather_rows, dtype=np.float32)[:, None]
    curve_mask = np.clip(1.0 - np.maximum(0.0, ry_norm - (1.0 - 0.45 * cx_norm)) * 2.5, 0.0, 1.0)
    spr_clean[-feather_rows:, :, 3] *= curve_mask * (1.0 - ry_norm * 0.85)
    return spr_clean


def life(frame, plates, t, alpha=1.0):
    if alpha < 0.02:
        return
    stands = _get_active_mushroom_stands(plates, t)
    stands = [(_clean_mushroom_sprite(stand[0]), *stand[1:]) for stand in stands]
    mushroom_shadows.apply(frame, mushroom_shadows.shadow_matte(plates, stands, t, alpha), t)
    for stand in stands:
        spr, x, y, scale, a_fade, wave_delay = stand[:6]
        ground_y = stand[6] if len(stand) > 6 else HORIZON - 1
        
        # Grounding Ambient Occlusion (AO) contact shadow with generous padding so GaussianBlur never clips to a box
        max_depth_to_water = max(2, HORIZON - 1 - ground_y)
        ao_w = max(18, int(spr.shape[1] * 0.26))
        ao_h = max(2, min(5, int(max_depth_to_water * 0.5)))
        ao_pad = max(12, ao_h * 3)
        ao_mh, ao_mw = (ao_h + ao_pad) * 2 + 1, (ao_w + ao_pad) * 2 + 1
        ao_mask = np.zeros((ao_mh, ao_mw), dtype=np.float32)
        cv2.ellipse(ao_mask, (ao_w + ao_pad, ao_h + ao_pad), (ao_w, ao_h), 0, 0, 360, 1.0, -1)
        ao_mask = cv2.GaussianBlur(ao_mask, (0, 0), max(1.5, ao_h * 0.8))
        cx_m = int(x + spr.shape[1] // 2)
        sy0 = max(0, ground_y - (ao_h + ao_pad))
        sy1 = min(HORIZON, ground_y + (ao_h + ao_pad) + 1)
        sx0 = max(0, cx_m - (ao_w + ao_pad))
        sx1 = min(WIDTH, cx_m + (ao_w + ao_pad) + 1)
        if sy1 > sy0 and sx1 > sx0:
            patch = ao_mask[sy0 - (ground_y - (ao_h + ao_pad)):sy1 - (ground_y - (ao_h + ao_pad)),
                            sx0 - (cx_m - (ao_w + ao_pad)):sx1 - (cx_m - (ao_w + ao_pad))]
            ao_factor = 1.0 - patch * (0.28 * alpha * a_fade)
            frame[sy0:sy1, sx0:sx1] = np.clip(
                frame[sy0:sy1, sx0:sx1].astype(np.float32) * ao_factor[:, :, None],
                0, 255
            ).astype(np.uint8)

        sh_m, sw_m = spr.shape[:2]

        # Capture live dune pixels BEFORE drawing sprite for dynamic ground occlusion (padded mask)
        lip_w = max(22, int(sw_m * 0.34))
        lip_h = max(6, min(12, int(sh_m * 0.07)))
        lip_pad = max(12, lip_h * 2)
        lx0 = max(0, cx_m - (lip_w + lip_pad))
        lx1 = min(WIDTH, cx_m + (lip_w + lip_pad) + 1)
        ly0 = max(0, ground_y - (lip_h + lip_pad))
        ly1 = min(HORIZON, ground_y + (lip_h + lip_pad) + 1)
        bg_dune = frame[ly0:ly1, lx0:lx1].copy() if (ly1 > ly0 and lx1 > lx0) else None

        # Seat mushroom roots firmly into the sand after stripping the studio pedestal
        y_draw = y + int(sh_m * 0.07)

        # Draw firmly grounded mushroom sprite
        over(frame, spr, x, y_draw, alpha * a_fade)

        # Dynamic Live-Dune Occlusion Mask: blends the actual lit dune pixels back over root tips
        if bg_dune is not None:
            lip_mask = np.zeros(((lip_h + lip_pad) * 2 + 1, (lip_w + lip_pad) * 2 + 1), dtype=np.float32)
            cv2.ellipse(lip_mask, (lip_w + lip_pad, lip_h + lip_pad), (lip_w, lip_h), 0, 0, 360, 1.0, -1)
            lip_mask = cv2.GaussianBlur(lip_mask, (0, 0), max(2.0, lip_h * 0.65))
            patch = lip_mask[(ly0 - (ground_y - (lip_h + lip_pad))):(ly1 - (ground_y - (lip_h + lip_pad))),
                             (lx0 - (cx_m - (lip_w + lip_pad))):(lx1 - (cx_m - (lip_w + lip_pad)))]
            blend_a = patch[:, :, None] * (0.85 * alpha * a_fade)
            frame_patch = frame[ly0:ly1, lx0:lx1].astype(np.float32)
            frame[ly0:ly1, lx0:lx1] = np.clip(frame_patch * (1.0 - blend_a) + bg_dune.astype(np.float32) * blend_a, 0, 255).astype(np.uint8)


def life_reflect(frame, plates, t, stillness=0.0):
    wave_factor = max(0.0, 1.0 - float(stillness))
    stands = _get_active_mushroom_stands(plates, t)

    for stand_index, stand in enumerate(stands):
        spr, x, y, scale, a_fade, wave_delay = stand[:6]
        sh, sw = spr.shape[:2]
        ref_h = int(sh * 0.82)
        if ref_h < 4:
            continue
        flipped = cv2.resize(spr[::-1], (sw, ref_h), interpolation=cv2.INTER_LINEAR)
        # Rich, radiant water-surface gradient reflecting the mushroom bloom on the ocean
        fade = np.linspace(0.68, 0.0, ref_h, dtype=np.float32)[:, None, None]
        flipped_rgba = flipped.copy()
        flipped_rgba[:, :, 3:4] *= fade
        
        # Depth parallax: closer stands refract more on the waves
        parallax = 1.40 if stand_index in (0, 1) else (1.0 if stand_index == 2 else 0.75)
        flipped_rgba = _water_wave_refraction(
            flipped_rgba, t, x, wave_factor, plates.get("audio_feats"), phase=x * 0.003, parallax=parallax
        )

        # Ocean wave reflection wobble matching passing wave dynamics with Tanpura stillness easing
        speed_factor = max(0.12, wave_factor)
        wobble = int(math.sin(t * (1.8 * speed_factor + 0.2) - (x - 340.0) * 0.006) * (6.5 * wave_factor * parallax))
        
        # Bioluminescent blue reflection for returning mushrooms
        if t >= 400.0:
            blue_ref_tint = np.array([230.0, 170.0, 50.0, 0.0], dtype=np.float32)
            flipped_rgba[:, :, :3] += blue_ref_tint[:3] * (flipped_rgba[:, :, 3:4] * 0.30)
            flipped_rgba = np.clip(flipped_rgba, 0, 255)

        over(frame, flipped_rgba, x + wobble, HORIZON - 2, a_fade * 0.78)


FOREST_ANCHORS = (340, 640, 980, 1260, 1540)
# Ridge 0 is farthest inland and ridge 3 is the nearest shelf. Keep the
# center-right trees inland and all roots above the waterline.
FOREST_GROUND_LAYERS = (2, 2, 0, 0, 1)
FOREST_DEPTH_VISIBILITY = (0.96, 1.0, 0.96, 0.94, 0.90)
FOREST_REFLECTION_VISIBILITY = (0.12, 0.16, 0.035, 0.03, 0.05)
FOREST_REFLECTION_HEIGHT = (0.38, 0.45, 0.25, 0.23, 0.26)
FOREST_GROUND_MARGIN = 18
FOREST_EMERGENCE_DELAY = (0.24, 0.36, 0.0, 0.08, 0.16)
FOREST_EMERGENCE_DURATION = 0.52


def forest_ground_y(plates, index):
    """Return the selected ridge shelf row for this tree anchor."""
    layers = plates.get("ridge_surface_layers")
    if layers is None:
        row = int(plates["ridge_surface_y"][FOREST_ANCHORS[index]])
    else:
        row = int(layers[FOREST_GROUND_LAYERS[index]][FOREST_ANCHORS[index]])
    return min(row, HORIZON - FOREST_GROUND_MARGIN)


def _ridge_visibility_mask(plates, depth, left, top, width, height):
    """Visibility mask behind all land shelves that are closer to camera."""
    visible = np.ones((height, width), dtype=np.float32)
    ridges = plates.get("ridges", ())
    if depth >= len(ridges) - 1:
        return visible

    x0, y0 = int(left), int(top)
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(WIDTH, x0 + width), min(HEIGHT, y0 + height)
    if dx1 <= dx0 or dy1 <= dy0:
        return visible
    sx0, sy0 = dx0 - x0, dy0 - y0
    sx1, sy1 = sx0 + dx1 - dx0, sy0 + dy1 - dy0
    blocked = np.zeros((dy1 - dy0, dx1 - dx0), dtype=np.float32)
    for ridge in ridges[depth + 1:]:
        np.maximum(blocked, ridge[dy0:dy1, dx0:dx1], out=blocked)
    visible[sy0:sy1, sx0:sx1] *= 1.0 - blocked
    return visible


def forest_emergence_alpha(t, index):
    """Stagger whole-tree reveals from the rear ridge toward the near hero tree."""
    p = np.clip((float(t) - FIR_EMERGENCE_START) /
                (FIR_EMERGENCE_END - FIR_EMERGENCE_START), 0.0, 1.0)
    local = np.clip((p - FOREST_EMERGENCE_DELAY[index]) / FOREST_EMERGENCE_DURATION, 0.0, 1.0)
    return float(smooth(float(local)))


def _tree_wind_and_contact(sprite, t, tree_x, tree_index, tree_depth, audio_feats=None):
    """Apply slow, phrase-led crown sway and dinosaur-brush physics.

    Roots at the bottom remain pinned (displacement = 0) while upper leaves
    flutter in the breeze and mid/lower foliage bends elastically when passing
    dinosaurs brush against the plant (especially the leftmost stand at x=340).
    """
    # Keep the 3rd (middle, index=2) pine tree completely still in the wind
    # where the Buddha face appears in the transition.
    # Let the wind arrive with the firs, then travel gently across the grove.
    # The hero tree at index 2 stays still for the Buddha transition.
    wind_strength = 0.0 if tree_index == 2 else smooth((t - 184.0) / 12.0)
    if tree_index != 2 and t >= 184.0:
        wind_strength *= 0.78 + 0.22 * _drone_swell_strength(
            audio_feats, t
        )

    # Check proximity to any dinosaur in the caravan for physical brush interaction
    dino_push = 0.0
    if tree_depth >= 1 and 232.0 <= t < 405.0:
        for d_id, dx_dino in herd(t):
            dist = dx_dino - tree_x
            if abs(dist) < 115.0:
                prox = smooth(1.0 - abs(dist) / 115.0)
                # Dinosaurs march East->West (-x), pushing foliage leftward with elastic bounce
                bounce = 1.0 + 0.25 * math.sin(t * 7.5 + d_id)
                dino_push -= 11.0 * prox * bounce

    if wind_strength < 0.005 and abs(dino_push) < 0.05:
        return sprite

    h, w = sprite.shape[:2]
    v = np.linspace(1.0, 0.0, h, dtype=np.float32)[:, None]  # 1 at crown, 0 at root
    # Lock the bottom 6% of rows so root grounding never shifts
    pin = np.clip((v - 0.04) / 0.12, 0.0, 1.0)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx_field = np.zeros((h, w), dtype=np.float32)
    if wind_strength >= 0.005:
        # Keep the central trunk steady; apply gentle, silky flutter to outer leaves/branches only
        trunk_dist = np.abs(xx - w * 0.5) / max(1.0, w * 0.5)
        leaf_mask = np.clip((trunk_dist - 0.14) / 0.32, 0.0, 1.0)
        gust = math.sin(t * (math.tau / 10.5) + tree_x * 0.005) + 0.25 * math.sin(t * 0.58 - tree_x * 0.008)
        leaf_flutter = np.sin(yy * 0.055 - t * 2.6 + xx * 0.025 + tree_index * 1.4)
        crown_lean = 1.1 * gust * (v ** 1.6)
        breeze_leaves = 2.6 * leaf_flutter * leaf_mask * (v ** 0.9)
        dx_field += wind_strength * (crown_lean + breeze_leaves) * pin

    if abs(dino_push) >= 0.05:
        contact_profile = np.exp(-0.5 * ((v - 0.36) / 0.28) ** 2) * pin
        dx_field += dino_push * contact_profile

    map_x = (xx - dx_field).astype(np.float32)
    return cv2.remap(sprite, map_x, yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))


def forest(frame, plates, t, presence, decay=0.0, depth_layers=None, respect_ridges=True):
    """Composite the selected whorl-firs with a soft celestial key and late-life fade."""
    if presence < 0.01:
        return
    day, warm, night = sky_weights(t)
    sun_body, moon_body = sun(t), moon(t)
    growing = decay < 0.001 and FIR_EMERGENCE_START <= t < FIR_EMERGENCE_END
    for index, (spr, x) in enumerate(zip(plates.get("forest", ()), FOREST_ANCHORS)):
        depth = FOREST_GROUND_LAYERS[index]
        if depth_layers is not None and depth not in depth_layers:
            continue
        # Soil-emergence & soil-decay lifecycle (no ghost fade-in/fade-out):
        # Trees physically push upward out of the sand during FIR_EMERGENCE,
        # and droop/sink back into the dune collar during decay.
        emerge_p = forest_emergence_alpha(t, index) if growing else 1.0
        if growing and emerge_p < 0.01:
            continue
        opacity = min(1.0, emerge_p * 3.5) if growing else presence
        if decay > 0.001:
            opacity *= 1.0 - smooth((decay - 0.75) / 0.25)
        tree_presence = opacity * FOREST_DEPTH_VISIBILITY[index]
        if tree_presence < 0.01:
            continue
        h, w = spr.shape[:2]
        ground_y = forest_ground_y(plates, index)
        # A dim, directionally offset ground shadow ties each cutout to the active lamp.
        dx, dy, shadow_rgb = _celestial_shadow(x, t, scale=min(1.3, w / 150.0))
        shadow_w = max(30, int(w * 0.62))
        shadow_h = max(8, int(12 + day * 5 + night * 3))
        shadow = np.zeros((shadow_h * 3, shadow_w * 3), np.uint8)
        cv2.ellipse(shadow, (shadow_w, shadow_h), (shadow_w // 2, shadow_h // 2), 0, 0, 360, 92, -1)
        shadow = cv2.GaussianBlur(shadow, (0, 0), max(2.0, shadow_h * 0.8)).astype(np.float32) / 255.0
        sx, sy = int(x + dx - shadow_w), ground_y - shadow_h // 2 + dy
        if respect_ridges:
            shadow *= _ridge_visibility_mask(plates, depth, sx, sy, shadow.shape[1], shadow.shape[0])
        y0, x0 = max(0, sy), max(0, sx)
        y1, x1 = min(HORIZON, sy + shadow.shape[0]), min(WIDTH, sx + shadow.shape[1])
        if y1 > y0 and x1 > x0:
            src = shadow[y0-sy:y1-sy, x0-sx:x1-sx, None] * tree_presence * 0.34
            tint = np.asarray(shadow_rgb, np.float32)
            frame[y0:y1, x0:x1] += (tint - frame[y0:y1, x0:x1]) * src

        sprite = spr.copy()
        vs_pine_sprout = plates.get("flow_pine_sprout_v2")
        vs_pine_decay = plates.get("flow_pine_decay_v2")
        if growing and vs_pine_sprout is not None:
            s_frame = vs_pine_sprout.get_frame(8.0 * emerge_p, loop=False)
            if s_frame is not None:
                s_rgba = s_frame.astype(np.float32)
                s_resized = cv2.resize(s_rgba, (w, h), interpolation=cv2.INTER_LINEAR)
                blend_mature = smooth((emerge_p - 0.80) / 0.20)
                sprite = sprite * blend_mature + s_resized * (1.0 - blend_mature)
        elif decay > 0.001 and vs_pine_decay is not None:
            d_frame = vs_pine_decay.get_frame(8.0 * float(np.clip(decay, 0.0, 1.0)), loop=False)
            if d_frame is not None:
                d_rgba = d_frame.astype(np.float32)
                d_resized = cv2.resize(d_rgba, (w, h), interpolation=cv2.INTER_LINEAR)
                blend_decay = smooth(decay / 0.22)
                sprite = sprite * (1.0 - blend_decay) + d_resized * blend_decay

        if growing:
            # The old opacity ramp saturated almost immediately, making the
            # bare-trunk phase read as a pop. Let the source growth plate carry
            # the silhouette while this pass keeps the edge alive and legible.
            opacity *= 0.76 + 0.24 * smooth(emerge_p)
            sprite = _organic_growth_motion(sprite, t, index, emerge_p)
        sprite = _tree_wind_and_contact(sprite, t, x, index, depth, plates.get("audio_feats"))
        if index == 0:
            # Subtle portrait depth-of-field blur on nearest foreground tree with large angular diameter
            sprite[:, :, :3] = cv2.GaussianBlur(sprite[:, :, :3], (5, 5), 1.25)
        # Daylight keeps the firs natural; moonlight cools the shaded side subtly.
        warmth = min(0.18, warm * 0.14 + (0.07 if sun_body is not None else 0.0))
        cool = night * 0.09
        sprite[:, :, 0] *= 1.0 + warmth - cool * 0.35
        sprite[:, :, 1] *= 1.0 + warmth * 0.22
        sprite[:, :, 2] *= 1.0 - warmth * 0.30 + cool
        if decay > 0.001:
            # Wither inward & desaturate to autumn-earth tones as it sinks into soil
            rows = np.linspace(0.35, 1.0, h, dtype=np.float32)[:, None]
            sprite[:, :, 3] *= 1.0 - decay * rows * 0.55
            leaf = np.array([108.0, 94.0, 75.0], np.float32)
            sprite[:, :, :3] += (leaf - sprite[:, :, :3]) * decay * 0.68
        # Align the source concept's five-tree rhythm to the established mushroom anchors.
        root_rows = plates.get("forest_root_rows", ())
        root_row = root_rows[index] if index < len(root_rows) else h
        # Physical soil emergence (upward) & decay (downward into soil)
        soil_offset = 0
        if growing and vs_pine_sprout is None:
            swell_boost = _drone_swell_strength(plates.get("audio_feats"), t) * 0.05
            ep = float(np.clip(emerge_p + swell_boost, 0.0, 1.0))
            soil_offset = int((1.0 - ep) * root_row * 0.88)
            unfurl_w = max(8, int(w * (0.70 + 0.30 * ep)))
            if unfurl_w != w:
                sprite = cv2.resize(sprite, (unfurl_w, h), interpolation=cv2.INTER_LINEAR)
                w = unfurl_w
        elif decay > 0.001 and vs_pine_decay is None:
            soil_offset = int(decay * root_row * 0.62)
            wither_w = max(8, int(w * (1.0 - 0.22 * decay)))
            if wither_w != w:
                sprite = cv2.resize(sprite, (wither_w, h), interpolation=cv2.INTER_LINEAR)
                w = wither_w
        if index != 2 and not growing and decay <= 0.001:
            # Parasympathetic drone-swell breathing (kept off the still 3rd center tree)
            swell_h_mod, swell_w_mod = _parasympathetic_swell_mod(t, plates.get("audio_feats"))
            bw = max(8, int(w * swell_w_mod))
            bh = max(8, int(h * swell_h_mod))
            if bw != w or bh != h:
                sprite = cv2.resize(sprite, (bw, bh), interpolation=cv2.INTER_LINEAR)
                soil_offset += h - bh
                w, h = bw, bh
        # Strip baked-in rectangular shadow pad across the full lower half (handles soil_offset during emergence)
        pad_rows = max(12, int(h * 0.45))
        sub_t = sprite[-pad_rows:, :, :]
        sat_t = np.max(sub_t[:, :, :3], axis=2) - np.min(sub_t[:, :, :3], axis=2)
        # Tree bark/foliage is opaque (>=0.92); rectangular shadow pads in the bottom 25% are semi-transparent (<0.92)
        is_box_pad = (sub_t[:, :, 3] < 0.82) & (sat_t < 35.0)
        sub_t[is_box_pad, 3] = 0.0
        bot_25 = max(8, int(h * 0.25))
        sub_25 = sprite[-bot_25:, :, :]
        sub_25[sub_25[:, :, 3] < 0.92, 3] = 0.0
        feather_rows = max(4, int(h * 0.05))
        sprite[-feather_rows:, :, 3] *= np.linspace(1.0, 0.0, feather_rows, dtype=np.float32)[:, None]
        left, top = int(x - w / 2), ground_y - root_row + 5 + soil_offset

        # Seamless Root Integration into Beach Soil:
        # Mask each column of the root flare to conform to the local ridge dune contour
        layers = plates.get("ridge_surface_layers")
        if layers is not None and depth < len(layers):
            surf = layers[depth]
            for c in range(w):
                xw = np.clip(left + c, 0, WIDTH - 1)
                y_soil = surf[xw]
                r_soil = int(y_soil - top)
                if 0 <= r_soil < h:
                    depth_in_sand = np.arange(h - r_soil, dtype=np.float32)
                    sprite[r_soil:, c, 3] *= np.clip(1.0 - depth_in_sand / 6.0, 0.0, 1.0)
                elif r_soil < 0:
                    sprite[:, c, 3] = 0.0

        if respect_ridges:
            sprite[:, :, 3] *= _ridge_visibility_mask(plates, depth, left, top, w, h)

        # Natural ambient occlusion (AO) contact shadow with generous padding so GaussianBlur never clips to a box
        ao_w = max(16, int(w * 0.28))
        ao_h = max(3, int(ao_w * 0.14))
        ao_pad = max(14, ao_h * 3)
        ao_mask = np.zeros(((ao_h + ao_pad) * 2 + 1, (ao_w + ao_pad) * 2 + 1), dtype=np.float32)
        cv2.ellipse(ao_mask, (ao_w + ao_pad, ao_h + ao_pad), (ao_w, ao_h), 0, 0, 360, 1.0, -1)
        ao_mask = cv2.GaussianBlur(ao_mask, (0, 0), max(2.0, ao_h * 0.8))
        sy0 = max(0, ground_y - (ao_h + ao_pad))
        sy1 = min(HORIZON, ground_y + (ao_h + ao_pad) + 1)
        sx0 = max(0, int(x) - (ao_w + ao_pad))
        sx1 = min(WIDTH, int(x) + (ao_w + ao_pad) + 1)
        if sy1 > sy0 and sx1 > sx0:
            patch = ao_mask[sy0 - (ground_y - (ao_h + ao_pad)):sy1 - (ground_y - (ao_h + ao_pad)),
                            sx0 - (int(x) - (ao_w + ao_pad)):sx1 - (int(x) - (ao_w + ao_pad))]
            ao_factor = 1.0 - patch * (0.32 * tree_presence)
            frame[sy0:sy1, sx0:sx1] = np.clip(
                frame[sy0:sy1, sx0:sx1].astype(np.float32) * ao_factor[:, :, None],
                0, 255
            ).astype(np.uint8)

        over(frame, sprite, left, top, tree_presence)

        # Foreground Sand Dune Drift Collar around tree root flare
        tree_lip_w = max(26, int(w * 0.38))
        tree_lip_h = max(4, int(h * 0.030))
        tree_lip_mask = np.zeros((tree_lip_h * 2 + 1, tree_lip_w * 2 + 1), dtype=np.float32)
        cv2.ellipse(tree_lip_mask, (tree_lip_w, tree_lip_h), (tree_lip_w, tree_lip_h), 0, 0, 180, 1.0, -1)
        tree_lip_mask = cv2.GaussianBlur(tree_lip_mask, (0, 0), max(1.2, tree_lip_h * 0.6))
        tlx0 = max(0, int(x) - tree_lip_w)
        tlx1 = min(WIDTH, int(x) + tree_lip_w + 1)
        tly0 = max(0, ground_y - 2)
        tly1 = min(HORIZON, ground_y + tree_lip_h + 1)
        if tly1 > tly0 and tlx1 > tlx0:
            patch = tree_lip_mask[(tly0 - (ground_y - 2)):(tly1 - (ground_y - 2)),
                                  (tlx0 - (int(x) - tree_lip_w)):(tlx1 - (int(x) - tree_lip_w))]
            day, warm, night = sky_weights(t)
            dune_sand_color = np.array([
                186.0 * warm + 150.0 * day + 42.0 * night,
                96.0 * warm + 142.0 * day + 40.0 * night,
                64.0 * warm + 160.0 * day + 68.0 * night
            ], dtype=np.float32)
            sand_col = dune_sand_color + np.array([20.0 * warm + 12.0 * day + 6.0 * night, 12.0 * warm + 8.0 * day + 6.0 * night, 6.0 * warm + 4.0 * day + 8.0 * night], dtype=np.float32)
            f_patch = frame[tly0:tly1, tlx0:tlx1].astype(np.float32)
            blend_a = patch[:, :, None] * (0.80 * tree_presence)
            frame[tly0:tly1, tlx0:tlx1] = np.clip(f_patch * (1.0 - blend_a) + sand_col * blend_a, 0, 255).astype(np.uint8)


def forest_reflect(frame, plates, t, presence, decay=0.0, stillness=0.0):
    if presence < 0.01:
        return
    wave_factor = max(0.0, 1.0 - float(stillness))
    day, warm, night = sky_weights(t)
    for index, (spr, x) in enumerate(zip(plates.get("forest", ()), FOREST_ANCHORS)):
        growing = decay < 0.001 and FIR_EMERGENCE_START <= t < FIR_EMERGENCE_END
        emerge_p = forest_emergence_alpha(t, index) if growing else 1.0
        if growing and emerge_p < 0.01:
            continue
        tree_alpha = min(1.0, emerge_p * 3.5) if growing else presence
        if decay > 0.001:
            tree_alpha *= 1.0 - smooth((decay - 0.75) / 0.25)
        tree_presence = (tree_alpha * FOREST_DEPTH_VISIBILITY[index]
                         * FOREST_REFLECTION_VISIBILITY[index])
        if tree_presence < 0.01:
            continue
        h, w = spr.shape[:2]
        src_for_ref = spr.copy()
        if growing and plates.get("flow_pine_sprout_v2") is not None:
            sf = plates["flow_pine_sprout_v2"].get_frame(8.0 * emerge_p, loop=False)
            if sf is not None:
                sr = cv2.resize(sf.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
                bm = smooth((emerge_p - 0.80) / 0.20)
                src_for_ref = src_for_ref * bm + sr * (1.0 - bm)
        elif decay > 0.001 and plates.get("flow_pine_decay_v2") is not None:
            df = plates["flow_pine_decay_v2"].get_frame(8.0 * float(np.clip(decay, 0.0, 1.0)), loop=False)
            if df is not None:
                dr = cv2.resize(df.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
                bd = smooth(decay / 0.22)
                src_for_ref = src_for_ref * (1.0 - bd) + dr * bd
        ref_src = _tree_wind_and_contact(src_for_ref, t, x, index, FOREST_GROUND_LAYERS[index], plates.get("audio_feats"))
        ref_scale = emerge_p if growing else max(0.25, 1.0 - 0.62 * decay)
        ref_h = max(6, int(h * FOREST_REFLECTION_HEIGHT[index] * ref_scale))
        ref_w = max(8, int(w * (0.70 + 0.30 * emerge_p if growing else 1.0 - 0.22 * decay)))
        reflected = cv2.resize(ref_src[::-1], (ref_w, ref_h), interpolation=cv2.INTER_LINEAR).copy()
        fade = np.linspace(0.36, 0.0, ref_h, dtype=np.float32)[:, None]
        reflected[:, :, 3] *= fade * (1.0 - decay * 0.45)
        reflected[:, :, 0] *= 1.0 + warm * 0.08
        reflected[:, :, 2] *= 1.0 + night * 0.06
        parallax = 1.35 if index in (0, 1) else (1.0 if index == 2 else 0.70)
        reflected = _water_wave_refraction(
            reflected, t, x, wave_factor, plates.get("audio_feats"), phase=index * 0.7, parallax=parallax
        )
        speed_factor = max(0.12, wave_factor)
        wobble = int(math.sin(t * (1.8 * speed_factor + 0.2) - (x - 340.0) * 0.006) * 5.0 * wave_factor * parallax)
        over(frame, reflected, x - ref_w / 2 + wobble, HORIZON + 2, tree_presence)


def solid(frame, t, lamp, alpha):
    """Removed: tetrahedron/polyhedron removed per creative master plan."""
    return


def birds(frame, plates, t, amount, stillness=0.0):
    if amount < 0.04:
        return
    ink = np.array([28, 22, 26], np.float32)
    water_ink = np.array([18, 48, 62], np.float32)
    n = 8 + int(amount * 8)
    
    # 1. Flocks flying in sky + direct reflections in ocean waves
    for i in range(n):
        x = int((t * 68.0 + i * 175.0) % (WIDTH + 80) - 40)
        y = int(96 + (i % 5) * 24 + math.sin(t * 1.7 + i) * 12)
        a = min(0.92, 0.38 + 0.52 * amount)
        wing = int(math.sin(t * 7.5 + i * 1.4) * 3)
        
        # Draw bird in sky
        for s in range(6):
            for px, py in ((x + s, y + s - wing), (x + 12 - s, y + s - wing)):
                if 0 <= px < WIDTH and 0 <= py < HORIZON - 35:
                    frame[py, px] = frame[py, px] * (1.0 - a) + ink * a
                    
        # Direct water wave reflections
        ref_y = HORIZON + int((HORIZON - y) * 0.42 + math.sin(t * 2.6 + x * 0.04) * 5)
        ref_x = x + int(math.sin(t * 3.4 + ref_y * 0.07) * 7)
        if HORIZON <= ref_y < HEIGHT - 2 and 0 <= ref_x < WIDTH - 14:
            ref_a = a * 0.38
            frame[ref_y:ref_y+2, ref_x:ref_x+14] = frame[ref_y:ref_y+2, ref_x:ref_x+14] * (1.0 - ref_a) + water_ink * ref_a

    # 2. Soaring Pterodactyl flying alongside bird flocks in the sky
    anim_ptero = plates.get("anim_pterodactyl")
    ptero = _pterodactyl_frame(anim_ptero, t) if anim_ptero is not None else plates.get("pokemon_pterodactyl")
    if ptero is not None and 242.0 <= t <= 342.0:
        # Flip horizontally first so head faces forward towards direction of travel (flying West / left)
        ptero = cv2.flip(ptero, 1)
        p_progress = (t - 242.0) / 100.0
        # Continuous majestic panoramic glide across the dawn sky
        p_x = lerp(WIDTH + 180.0, -220.0, smooth(p_progress))
        p_y = 130.0 + 16.0 * math.sin(p_progress * math.pi * 3.0)
        # Aerodynamic banking angle derived from flight trajectory derivative
        p_tilt = -math.cos(p_progress * math.pi * 3.0) * 7.5
        pw, ph = ptero.shape[1], ptero.shape[0]
        M_ptero = cv2.getRotationMatrix2D((pw / 2, ph / 2), p_tilt, 1.0)
        rot_ptero = cv2.warpAffine(ptero, M_ptero, (pw, ph), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        over(frame, rot_ptero, p_x - pw / 2, p_y - ph / 2, min(0.95, 0.45 + 0.5 * amount))

        pterodactyl_reflect(
            frame,
            rot_ptero,
            p_x,
            p_y,
            t,
            min(0.95, 0.45 + 0.5 * amount),
            stillness=stillness,
            audio_feats=plates.get("audio_feats"),
        )

    # Note: Marine animals (flying fish, plesiosaur, leviathan) temporarily removed per creative plan
    # for dedicated multi-frame Flow animation enhancement.


def pterodactyl_reflect(frame, sprite, center_x, sky_y, t, alpha=0.65, stillness=0.0, audio_feats=None):
    """Paint a compressed, altitude-shifted flying-reptile reflection on the sea."""
    if sprite is None or alpha < 0.02:
        return
    sh, sw = sprite.shape[:2]
    altitude = max(0.0, HORIZON - float(sky_y))
    # Higher flight produces a shorter, more displaced reflection with a wider ripple.
    scale_y = float(np.clip(0.78 - altitude / 2200.0, 0.52, 0.78))
    ref_h = max(12, int(sh * scale_y))
    ref_y = HORIZON + int(altitude * 0.42)
    wave = max(0.0, 1.0 - float(stillness))
    wobble = math.sin(t * 3.1 + center_x * 0.024) * (10.0 + altitude * 0.012) * wave
    ref_w = max(12, int(sw * (0.95 + 0.05 * scale_y)))
    reflection = cv2.resize(sprite[::-1], (ref_w, ref_h), interpolation=cv2.INTER_AREA).copy()

    day, warm, night = sky_weights(t)
    tint = (np.array([48, 68, 82], np.float32) * day
            + np.array([96, 62, 38], np.float32) * warm
            + np.array([42, 88, 148], np.float32) * night)
    reflection[:, :, :3] = np.clip(reflection[:, :, :3] * 0.65 + tint, 0, 255)
    fresnel = float(np.clip(1.0 - altitude / 1400.0, 0.58, 0.92))
    fade = np.linspace(0.92, 0.32, ref_h, dtype=np.float32)[:, None, None]
    ripple = 0.84 + 0.16 * np.sin(np.arange(ref_h, dtype=np.float32)[:, None, None] * 0.32 + t * 4.0)
    reflection[:, :, 3:4] = np.clip(reflection[:, :, 3:4] * fade * ripple, 0, 255)
    reflection = _water_wave_refraction(
        reflection, t, center_x, wave, audio_feats, phase=1.3, parallax=0.75
    )
    if ref_y < HEIGHT - 1:
        over(frame, reflection, center_x - ref_w / 2 + wobble, ref_y, min(0.92, alpha * fresnel))


def _draw_grazing_sauropod(frame, x, y, neck_bend, t):
    """Draws hero sauropod with neck bending down into plant fronds to graze."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (500, 280), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    hide = (120, 108, 80, 255)
    shade = (70, 58, 48, 255)
    belly = (165, 148, 115, 255)
    light = (215, 185, 130, 255)
    rim = (255, 225, 150, 255)

    # Torso and lower flank countershading
    d.polygon([(110, 125), (170, 95), (290, 95), (350, 120), (370, 155), (320, 185), (180, 185), (120, 155)], fill=hide)
    d.ellipse((140, 85, 330, 185), fill=hide)
    d.ellipse((150, 120, 310, 180), fill=belly)

    # Tail held high
    d.polygon([(120, 135), (70, 115), (20, 85), (5, 75), (25, 95), (80, 135), (130, 155)], fill=hide)
    d.line([(5, 75), (20, 85), (70, 115), (120, 135)], fill=rim, width=2)

    # Animated neck IK bending down to canopy foliage
    base_n = (325, 120)
    hx = 360 + int(neck_bend * 45)
    hy = 28 + int(neck_bend * 125)
    mx = 345 + int(neck_bend * 26)
    my = 72 + int(neck_bend * 62)

    pts = [base_n, (mx, my), (hx, hy)]
    d.line(pts, fill=hide, width=32, joint="curve")
    d.line([(pts[0][0], pts[0][1] - 8), (pts[1][0], pts[1][1] - 8), (pts[2][0], pts[2][1] - 8)], fill=rim, width=3, joint="curve")

    # Head with chewing motion
    head_chew = math.sin(t * 18.0) * 3.5 if neck_bend > 0.4 else 0.0
    d.ellipse((hx - 20, hy - 14, hx + 20, hy + 14), fill=hide)
    d.ellipse((hx + 5, hy - 7, hx + 10, hy - 2), fill=(30, 24, 20, 255))
    d.ellipse((hx + 7, hy - 5, hx + 9, hy - 3), fill=(255, 235, 160, 255))
    
    if head_chew != 0.0:
        d.line([(hx - 10, hy + 10), (hx + 14, hy + 10 + int(head_chew))], fill=(22, 18, 16, 255), width=3)
        # Drifting green leaf nibbles
        for k in range(3):
            ly = hy + 14 + int((t * 24 + k * 7) % 18)
            lx = hx + 8 + int(math.sin(t * 8 + k) * 6)
            d.ellipse((lx - 2, ly - 2, lx + 2, ly + 2), fill=(75, 140, 55, 230))

    # Columnar limbs with walking cycle
    leg_phase = t * 3.5
    for idx, lx in enumerate([185, 295]):
        swing = math.sin(leg_phase + idx * math.pi) * 12.0
        d.polygon([(lx - 12 + swing*0.5, 150), (lx - 10 - swing*0.5, 245), (lx + 16 - swing*0.5, 245), (lx + 18 + swing*0.5, 155)], fill=shade)
        d.line([(lx - 8 - swing*0.5, 160), (lx - 8 - swing*0.5, 240)], fill=light, width=4)
        d.polygon([(lx - 14 - swing*0.5, 240), (lx + 20 - swing*0.5, 240), (lx + 18 - swing*0.5, 248), (lx - 16 - swing*0.5, 248)], fill=(190, 165, 120, 255))

    arr = np.asarray(im, dtype=np.float32)
    arr[:, :, 3] *= 1.0 / 255.0
    over(frame, arr, x, y, 0.96)


def ridge_elevation_y(x):
    """Calculates terrain elevation: dinosaurs walk gracefully along the lower coastal shelf close to the water body."""
    ridge = 52.0 * math.exp(-x / 800.0) + 30.0 * math.exp(-(WIDTH - x) / 700.0)
    wave = 10.0 * math.sin(x * 0.0035 + 0.6) + 5.0 * math.cos(x * 0.007)
    return HORIZON - 16.0 - (ridge + wave)


def _draw_soft_dino_shadow(frame, cx, cy, rx, ry, shadow_tint, opacity=0.42):
    """Draw a single soft, feathered ground shadow from the singular light source."""
    rx = max(12, int(rx))
    ry = max(4, int(ry))
    pad = max(8, int(ry * 1.2))
    mw, mh = (rx + pad) * 2 + 1, (ry + pad) * 2 + 1
    mask = np.zeros((mh, mw), dtype=np.float32)
    cv2.ellipse(mask, (rx + pad, ry + pad), (rx, ry), 0, 0, 360, 1.0, -1)
    mask = cv2.GaussianBlur(mask, (0, 0), max(2.5, ry * 0.65))
    x0, y0 = int(cx) - (rx + pad), int(cy) - (ry + pad)
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(WIDTH, x0 + mw), min(HORIZON, y0 + mh)
    if dx1 > dx0 and dy1 > dy0:
        patch = mask[dy0 - y0:dy1 - y0, dx0 - x0:dx1 - x0, None] * opacity
        tint = np.asarray(shadow_tint, dtype=np.float32)
        frame[dy0:dy1, dx0:dx1] += (tint - frame[dy0:dy1, dx0:dx1]) * patch


def beasts(frame, plates, herd, t=0.0):
    if not herd:
        return
    forms = plates["beasts"]
    
    # Audio accents affect light/shadow only; gait timing stays temporally smooth.
    audio_feats = plates.get("audio_feats")
    f_idx = min(len(audio_feats) - 1, max(0, int(t * 24.0))) if audio_feats is not None else 0
    piano_onset = float(audio_feats[f_idx, 9]) if audio_feats is not None else 0.0
    piano_energy = float(audio_feats[f_idx, 5]) if audio_feats is not None else 0.0
    
    t_piano = t

    for d_id, x in herd:
        ground = ridge_elevation_y(x)
        # 1. Hero Sauropod (d_id == 0) - Character-driven Grass-Sauropod
        if d_id == 0:
            anim_sauropod = plates.get("anim_sauropod")
            hero_spr = _dino_walk_frame(anim_sauropod, d_id, t_piano) if anim_sauropod is not None else plates.get("pokemon_sauropod")
            neck_bend = max(0.0, math.sin((t - 258.0) / 30.0 * math.pi)) if 258.0 <= t <= 288.0 else 0.0
            
            if hero_spr is not None:
                hw, hh = hero_spr.shape[1], hero_spr.shape[0]
                # Single soft ground shadow aligned to the singular sun/moon vector
                shad_rx = int(120 * (1.0 + 0.08 * piano_onset))
                shad_ry = int(13 * (1.0 + 0.10 * piano_onset))
                shadow_dx, shadow_dy, shadow_tint = _celestial_shadow(x, t, scale=0.45)
                _draw_soft_dino_shadow(frame, x + shadow_dx, ground + shadow_dy * 0.35, shad_rx, shad_ry, shadow_tint, opacity=0.44)
                sy = ground - hh + 6
                over(frame, hero_spr, x - hw / 2, sy, 0.98 * _edge_presence(x, hw))
            else:
                sprite_y = ground - 280 + 4
                shadow_dx, shadow_dy, shadow_tint = _celestial_shadow(x, t, scale=0.45)
                _draw_soft_dino_shadow(frame, x + 10 + shadow_dx, ground + shadow_dy * 0.35, 140, 14, shadow_tint, opacity=0.44)
                _draw_grazing_sauropod(frame, x - 250, sprite_y, neck_bend, t)
        else:
            # Trailing species: Hadrosaur (1), Ankylosaur (2), Raptor (3)
            anim_hadro = plates.get("anim_hadrosaur")
            anim_anky = plates.get("anim_ankylosaur")
            anim_raptor = plates.get("anim_raptor")
            if d_id == 1 and anim_hadro is not None:
                sprite = _dino_walk_frame(anim_hadro, d_id, t_piano)
            elif d_id == 2 and anim_anky is not None:
                sprite = _dino_walk_frame(anim_anky, d_id, t_piano)
            elif d_id == 3 and anim_raptor is not None:
                sprite = _dino_walk_frame(anim_raptor, d_id, t_piano)
            else:
                sprite = forms[d_id % len(forms)]
            sw, sh = sprite.shape[1], sprite.shape[0]
            sy = ground - sh + 5
            # Single soft ground shadow sized to this species along the singular light vector
            shad_r = int(sw * 0.34 * (1.0 + 0.08 * piano_onset))
            shadow_dx, shadow_dy, shadow_tint = _celestial_shadow(x, t, scale=min(0.45, sw / 360.0))
            _draw_soft_dino_shadow(frame, x + shadow_dx, ground + shadow_dy * 0.35, shad_r, 9, shadow_tint, opacity=0.42)
            over(frame, sprite, x - sw / 2, sy, 0.96 * _edge_presence(x, sw))


def beasts_reflect(frame, plates, herd, t=0.0, stillness=0.0):
    """Renders wave-rippled watery reflections of the dinosaur caravan on the ocean below."""
    if not herd:
        return
    audio_feats = plates.get("audio_feats")
    f_idx = min(len(audio_feats) - 1, max(0, int(t * 24.0))) if audio_feats is not None else 0
    piano_onset = float(audio_feats[f_idx, 9]) if audio_feats is not None else 0.0
    t_piano = t
    forms = plates["beasts"]
    
    # Stillness factor: when Tanpura swells (stillness -> 1.0), wobble attenuates to 0.0
    wave_factor = max(0.0, 1.0 - float(stillness))

    for d_id, x in herd:
        ground = ridge_elevation_y(x)
        if d_id == 0:
            anim_sauropod = plates.get("anim_sauropod")
            spr = _dino_walk_frame(anim_sauropod, d_id, t_piano) if anim_sauropod is not None else plates.get("pokemon_sauropod")
        elif d_id == 1:
            anim_hadro = plates.get("anim_hadrosaur")
            spr = _dino_walk_frame(anim_hadro, d_id, t_piano) if anim_hadro is not None else forms[1 % len(forms)]
        elif d_id == 2:
            anim_anky = plates.get("anim_ankylosaur")
            spr = _dino_walk_frame(anim_anky, d_id, t_piano) if anim_anky is not None else forms[2 % len(forms)]
        elif d_id == 3:
            anim_raptor = plates.get("anim_raptor")
            spr = _dino_walk_frame(anim_raptor, d_id, t_piano) if anim_raptor is not None else forms[3 % len(forms)]
        else:
            spr = forms[d_id % len(forms)]
        
        if spr is None:
            continue
        sw, sh = spr.shape[1], spr.shape[0]
        
        # When water is still (Tanpura in full force), wave_wobble is exactly 0.0!
        wave_wobble = math.sin(t * 2.8 + x * 0.02) * 5.0 * wave_factor
        ref_y = HORIZON + 2 + int(abs(wave_wobble) * 0.4)
        ref_x = int(x - sw / 2 + wave_wobble)
        
        if HORIZON <= ref_y < HEIGHT - 10 and -sw < ref_x < WIDTH:
            max_ref_h = min(sh, HEIGHT - ref_y)
            if max_ref_h > 10:
                # Derive the water tint from the actual exposure and visible moon altitude.
                day, warm, night = sky_weights(t)
                moon_body = moon(t)
                moon_visibility = (smooth((moon_body[1] + 12.0) / 30.0)
                                   if moon_body is not None else 0.0)
                night_factor = night * (0.25 + 0.75 * moon_visibility)
                sun_body = sun(t)
                sun_visibility = (day * smooth((sun_body[1] + 12.0) / 30.0)
                                  if sun_body is not None else 0.0)
                
                # Water images stay subordinate to the animal: reflected light
                # is broad and soft, never a second crisp dinosaur silhouette.
                top_fade = lerp(0.30, 0.66, night_factor) + 0.035 * float(stillness)
                bot_fade = lerp(0.01, 0.07, night_factor)
                fade = np.linspace(top_fade, bot_fade, max_ref_h, dtype=np.float32)[:, None, None]
                
                ref_sprite = spr[:max_ref_h][::-1].copy()
                ref_sprite[:, :, 3:4] *= fade * (0.80 + 0.20 * piano_onset) * _edge_presence(x, sw)
                
                # In daylight: warm amber-teal tint; At night: luminous moonlit silvery-blue radiance
                # Moonlight lifts the reflection without overpowering the animal above it.
                r_add = 9.0 + 8.0 * sun_visibility + 24.0 * warm + 48.0 * night_factor + 5.0 * crimson(t)
                g_add = 11.0 + 5.0 * sun_visibility + 14.0 * warm + 66.0 * night_factor + 3.0 * crimson(t)
                b_add = 15.0 + 3.0 * sun_visibility + 6.0 * warm + 82.0 * night_factor + 8.0 * crimson(t)
                
                ref_sprite[:, :, 0] = np.clip(ref_sprite[:, :, 0] * 0.70 + r_add, 0, 255)
                ref_sprite[:, :, 1] = np.clip(ref_sprite[:, :, 1] * 0.78 + g_add, 0, 255)
                ref_sprite[:, :, 2] = np.clip(ref_sprite[:, :, 2] * 0.85 + b_add, 0, 255)
                
                # Subtle water crest lines shimmering through the reflection
                wave_shimmer = 1.0 + 0.18 * np.sin(np.arange(max_ref_h)[:, None, None] * 0.16 + t * 3.5) * wave_factor
                ref_sprite[:, :, 3:4] = np.clip(ref_sprite[:, :, 3:4] * wave_shimmer, 0, 255)
                ref_sprite = _water_wave_refraction(
                    ref_sprite, t, x, wave_factor, audio_feats, phase=d_id * 0.8, parallax=0.85
                )
                
                # A slight blur gives the mirrored form a water-soft edge.
                ref_sprite[:, :, :3] = cv2.GaussianBlur(ref_sprite[:, :, :3], (0, 0), 1.1)
                ref_sprite[:, :, 3] = cv2.GaussianBlur(ref_sprite[:, :, 3], (0, 0), 1.2 + 0.75 * night_factor)
                eff_over_alpha = lerp(0.46, 0.64, night_factor)
                over(frame, ref_sprite, ref_x, ref_y, eff_over_alpha)


_VAN_GOGH_HALO_SPRITE = None


def _get_van_gogh_halo_sprite():
    global _VAN_GOGH_HALO_SPRITE
    if _VAN_GOGH_HALO_SPRITE is None:
        dim = 96
        center = (dim - 1) / 2.0
        ys, xs = np.ogrid[:dim, :dim]
        dist = np.hypot(xs - center, ys - center) / (dim * 0.48)
        
        # Outer ethereal cyan aura
        outer = np.exp(-0.5 * (dist / 0.52) ** 2) * 0.42
        # Mid golden impasto ring (Van Gogh Starry Night halo)
        ring_dist = np.abs(dist - 0.48)
        ring = np.exp(-0.5 * (ring_dist / 0.13) ** 2) * 0.62
        
        alpha = np.clip(outer + ring, 0.0, 1.0)
        gold = np.array([125.0, 205.0, 255.0], dtype=np.float32)  # BGR
        cyan = np.array([245.0, 215.0, 160.0], dtype=np.float32)  # BGR
        
        bgr = (cyan * outer[:, :, None] + gold * ring[:, :, None]) / np.maximum(1e-4, outer[:, :, None] + ring[:, :, None])
        
        sprite = np.zeros((dim, dim, 4), dtype=np.float32)
        sprite[:, :, :3] = bgr
        sprite[:, :, 3] = alpha
        _VAN_GOGH_HALO_SPRITE = sprite
    return _VAN_GOGH_HALO_SPRITE


def _van_gogh_celestial_currents(frame, t, alpha):
    """Render subtle swirling starlight currents across the upper sky inspired by Van Gogh's Starry Night."""
    if alpha < 0.06:
        return
    t_slow = t * 0.12
    strip_w, strip_h = 384, 160
    strip = np.zeros((strip_h, strip_w, 3), dtype=np.float32)
    
    x_coords = np.arange(strip_w, dtype=np.float32)
    # Primary swirling stream across the sky
    y_wave1 = 65.0 + 26.0 * np.sin(x_coords * 0.018 + t_slow) + 14.0 * np.cos(x_coords * 0.035 - t_slow * 0.8)
    # Secondary counter-stream
    y_wave2 = 105.0 + 22.0 * np.sin(x_coords * 0.022 - t_slow * 1.1) + 16.0 * np.sin(x_coords * 0.01 + t_slow * 0.5)
    
    pts1 = np.column_stack([x_coords, np.clip(y_wave1, 0, strip_h - 1)]).astype(np.int32)
    cv2.polylines(strip, [pts1], False, (220, 195, 140), 4, cv2.LINE_AA)
    
    pts2 = np.column_stack([x_coords, np.clip(y_wave2, 0, strip_h - 1)]).astype(np.int32)
    cv2.polylines(strip, [pts2], False, (245, 215, 165), 3, cv2.LINE_AA)
    
    strip = cv2.GaussianBlur(strip, (0, 0), 5.5)
    
    full_currents = cv2.resize(strip, (WIDTH, strip_h * 2), interpolation=cv2.INTER_LINEAR)
    y0, y1 = 20, min(HORIZON - 30, 20 + full_currents.shape[0])
    ch = y1 - y0
    
    current_alpha = min(0.22, 0.15 * alpha)
    frame[y0:y1, :] += full_currents[:ch, :] * current_alpha


def shimmering_stars(frame, plates, t, night_amount, stillness=0.0):
    """Renders shimmering celestial stars with subtle breathing halos and ocean mirror reflections in a pristine, clear night sky."""
    if night_amount < 0.04:
        return
    star_spr = plates.get("star_sprite")
    if star_spr is None:
        return
    
    # Sky clarity: swirling current bands disabled to keep night sky clear and serene

    # Constellation coordinates across the night sky (x, y, base_size, frequency, phase)
    constellations = [
        (220, 75, 26, 1.8, 0.2),
        (460, 135, 34, 2.3, 1.4),
        (720, 60, 46, 1.5, 2.7),   # Zenith radiant star
        (960, 115, 30, 2.1, 0.9),
        (1210, 70, 40, 1.7, 3.1),
        (1450, 125, 28, 2.5, 1.8),
        (1680, 85, 32, 1.9, 0.5),
        (340, 185, 22, 2.7, 2.2),
        (830, 190, 24, 2.4, 1.1),
        (1330, 180, 26, 2.2, 3.5),
        (1580, 210, 22, 2.6, 0.8),
    ]
    
    halo_spr = _get_van_gogh_halo_sprite()
    music_e = mirage.music_energy(plates.get("audio_feats"), t)
    for sx0, sy0, base_sz, freq, phase in constellations:
        # Time-lapse star-sheet sweep across the heavens
        sx = int((sx0 + (t - 120.0) * 6.5) % WIDTH)
        sy = int(max(28, min(HORIZON - 40, sy0 + 18.0 * math.sin((t - 120.0) * 0.025 + sx0 * 0.002))))
        # Scintillation twinkle pulse
        shimmer = 0.5 + 0.5 * math.sin(t * freq + phase)
        shimmer_slow = 0.7 + 0.3 * math.cos(t * (freq * 0.38) + phase)
        sz = max(10, int(base_sz * (0.85 + 0.30 * shimmer)))
        alpha = night_amount * min(0.96, 0.45 + 0.50 * shimmer * shimmer_slow)
        
        # Subtle starlight halo keeping the sky clear and pristine, breathing with the music
        halo_sz = max(12, int(sz * 1.25))
        halo_pulse = 0.5 + 0.5 * math.sin(t * (freq * 0.8) + phase)
        halo_alpha = alpha * 0.16 * (0.70 + 0.30 * halo_pulse) * (0.85 + 0.30 * music_e)
        scaled_halo = cv2.resize(halo_spr, (halo_sz, halo_sz), interpolation=cv2.INTER_LINEAR)
        over(frame, scaled_halo, sx - halo_sz // 2, sy - halo_sz // 2, halo_alpha)

        # Core radiant star sprite
        scaled_star = cv2.resize(star_spr, (sz, sz), interpolation=cv2.INTER_AREA)
        over(frame, scaled_star, sx - sz // 2, sy - sz // 2, alpha)

        # Still mirror reflection on the ocean when Tanpura brings mind/water to complete stillness
        if stillness > 0.05:
            ref_y = HORIZON + int((HORIZON - sy) * 0.75)
            if ref_y < HEIGHT - 20:
                ref_sz = max(6, int(sz * 0.75))
                ref_alpha = alpha * 0.45 * float(stillness)
                ref_star = cv2.resize(scaled_star, (ref_sz, ref_sz), interpolation=cv2.INTER_AREA)
                over(frame, ref_star, sx - ref_sz // 2, ref_y - ref_sz // 2, ref_alpha)
                # Halo reflection on calm water
                ref_halo_sz = max(10, int(halo_sz * 0.75))
                ref_halo = cv2.resize(scaled_halo, (ref_halo_sz, ref_halo_sz), interpolation=cv2.INTER_LINEAR)
                over(frame, ref_halo, sx - ref_halo_sz // 2, ref_y - ref_halo_sz // 2, halo_alpha * 0.40 * float(stillness))


def _ship_for_near(plates, near):
    """Scale the saucer continuously with camera depth instead of size stepping."""
    source = plates.get("ship_src")
    if source is None:
        source = plates["ships"][0]
        return source
    near = min(1.0, max(0.0, float(near)))
    # Preserve the landed scale at near=0.70 while letting the craft recede
    # convincingly toward -Z instead of stopping at 62% of its original size.
    factor = 0.18 + 1.56 * near
    w = max(8, int(round(source.shape[1] * factor)))
    h = max(8, int(round(source.shape[0] * factor)))
    return cv2.resize(source, (w, h), interpolation=cv2.INTER_LINEAR)


def craft(frame, plates, body):
    if body is None:
        return
    x, y, near = body[:3]
    visibility = float(body[3]) if len(body) > 3 else 1.0
    sprite = _ship_for_near(plates, near)
    over(
        frame,
        sprite,
        x - sprite.shape[1] / 2,
        y - sprite.shape[0] / 2,
        visibility * min(1.0, 0.25 + near * 4.0) * _edge_presence(x, sprite.shape[1]),
    )


def craft_reflect(frame, plates, body, t, stillness=0.0):
    """Render a faint, wave-softened saucer reflection; the broad cue is in water.paint."""
    if body is None:
        return
    x, y, near = body[:3]
    visibility = float(body[3]) if len(body) > 3 else 1.0
    sprite = _ship_for_near(plates, near)
    if sprite is None:
        return
    sw, sh = sprite.shape[1], sprite.shape[0]
    
    # Height of ship above horizon determines reflection vertical position and scale
    alt_above_water = max(0.0, float(HORIZON - y))
    ref_y = HORIZON + 2 + int(alt_above_water * 0.35)
    wave_wobble = math.sin(t * 1.7 + x * 0.015) * 3.5
    ref_x = int(x - sw / 2 + wave_wobble)
    
    if HORIZON <= ref_y < HEIGHT - 10 and -sw < ref_x < WIDTH:
        max_h = min(sh, HEIGHT - ref_y)
        if max_h > 8:
            ref_sprite = sprite[:max_h][::-1].copy()
            # Celestial luminescent starlight tint
            ref_sprite[:, :, 0] = np.clip(ref_sprite[:, :, 0] * 0.78 + 20, 0, 255)
            ref_sprite[:, :, 1] = np.clip(ref_sprite[:, :, 1] * 0.82 + 22, 0, 255)
            ref_sprite[:, :, 2] = np.clip(ref_sprite[:, :, 2] * 0.90 + 30, 0, 255)
            ref_sprite = _water_wave_refraction(
                ref_sprite, t, x, max(0.0, 1.0 - float(stillness)), plates.get("audio_feats"), phase=1.4
            )
            alpha = min(0.16, (0.025 + 0.13 * near) * max(0.0, 1.0 - alt_above_water / 420.0))
            alpha *= visibility * _edge_presence(x, sw)
            if alpha > 0.02:
                over(frame, ref_sprite, ref_x, ref_y, alpha)
