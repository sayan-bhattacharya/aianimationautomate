"""Build distinct B-roll loops for the four ending telemetry CRTs."""
import os
import cv2
import numpy as np

FPS = 24
LOOP_SECONDS = 22
FRAME_COUNT = FPS * LOOP_SECONDS
# The source studio monitors are portrait-oriented. Build portrait feeds so
# the compositor never has to stretch landscape Buddha footage into them.
FRAME_SIZE = (240, 320)


def _read_plate(path):
    image = cv2.imread(path, cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(f"Required Buddha screen plate not found: {path}")
    # The compositor stores and blends plates in RGB order; OpenCV loads BGR.
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def _detail_crop(image, center_x=0.52, center_y=0.43, zoom=1.8):
    """Create a high-resolution alternate shot from the same Buddha plate."""
    h, w = image.shape[:2]
    crop_w = max(16, int(w / zoom))
    crop_h = max(16, int(h / zoom))
    cx, cy = center_x * w, center_y * h
    x0 = int(np.clip(cx - crop_w / 2, 0, w - crop_w))
    y0 = int(np.clip(cy - crop_h / 2, 0, h - crop_h))
    return image[y0:y0 + crop_h, x0:x0 + crop_w].copy()


def _ken_burns(image, frame_index, variant=0):
    """Aspect-preserving crop with a slow, deterministic zoom and pan."""
    out_w, out_h = FRAME_SIZE
    src_h, src_w = image.shape[:2]
    aspect = out_w / out_h
    base_w = min(src_w, int(src_h * aspect))
    base_h = min(src_h, int(base_w / aspect))
    phase = frame_index / float(FRAME_COUNT)
    # Ease in/out so the loop has no abrupt pan reversal.
    travel = 0.5 - 0.5 * np.cos(phase * 2.0 * np.pi)
    zoom = 1.02 + 0.15 * (0.5 - 0.5 * np.cos(phase * 2.0 * np.pi))
    crop_w = max(8, int(base_w / zoom))
    crop_h = max(8, int(base_h / zoom))
    center_x = src_w * (0.5 + (travel - 0.5) * (0.08 if variant == 0 else -0.06))
    center_y = src_h * (0.5 + (travel - 0.5) * 0.035)
    x0 = int(np.clip(center_x - crop_w / 2, 0, src_w - crop_w))
    y0 = int(np.clip(center_y - crop_h / 2, 0, src_h - crop_h))
    crop = image[y0:y0 + crop_h, x0:x0 + crop_w]
    frame = cv2.resize(crop, FRAME_SIZE, interpolation=cv2.INTER_LANCZOS4)

    # A restrained film transfer: slightly warm phosphor, not noisy or glitchy.
    frame = frame.astype(np.float32)
    frame[:, :, 2] *= 1.035
    frame[:, :, 0] *= 0.94
    yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
    nx = (xx - (out_w - 1) * 0.5) / ((out_w - 1) * 0.5)
    ny = (yy - (out_h - 1) * 0.5) / ((out_h - 1) * 0.5)
    vignette = np.clip(1.0 - 0.11 * (nx * nx + ny * ny), 0.80, 1.0)
    frame *= vignette[:, :, None]
    frame[::2] *= 0.92  # soft 1970s CRT scanlines
    return np.clip(frame, 0, 255).astype(np.uint8)


def _make_loop(plates, variant=0):
    frames = []
    for i in range(FRAME_COUNT):
        half = FRAME_COUNT // 2
        source_a, source_b = plates
        if i < half:
            local = i
            source = source_a
        else:
            local = i - half
            source = source_b
        # Keep each plate on screen long enough to read, with a clean 1-second dissolve.
        cross = FPS
        if local < cross:
            previous = source_b if i < half else source_a
            a = local / float(cross)
            current = _ken_burns(source, i, variant)
            prior = _ken_burns(previous, (i - cross) % FRAME_COUNT, variant)
            current = cv2.addWeighted(prior, 1.0 - a, current, a, 0.0)
        elif local >= half - cross:
            next_source = source_b if i < half else source_a
            a = (local - (half - cross)) / float(cross)
            current = _ken_burns(source, i, variant)
            nxt = _ken_burns(next_source, (i + cross) % FRAME_COUNT, variant)
            current = cv2.addWeighted(current, 1.0 - a, nxt, a, 0.0)
        else:
            current = _ken_burns(source, i, variant)
        frames.append(current)
    return np.asarray(frames, dtype=np.uint8)


def _dinosaur_plate(asset_path):
    """Make a closed-loop forest-floor dinosaur plate from the alpha sprite."""
    sprite = cv2.imread(asset_path, cv2.IMREAD_UNCHANGED)
    if sprite is None or sprite.ndim != 3 or sprite.shape[2] != 4:
        raise FileNotFoundError(f"Required dinosaur screen asset not found: {asset_path}")
    sprite = cv2.cvtColor(sprite, cv2.COLOR_BGRA2RGBA)
    out_w, out_h = FRAME_SIZE
    frames = []
    for i in range(FRAME_COUNT):
        # Include the identical start pose at the end of the cache. This makes
        # the actual frame N-1 -> frame 0 transition exact, not just close.
        phase = 2.0 * np.pi * i / max(1, FRAME_COUNT - 1)
        half_phase = np.pi * i / max(1, FRAME_COUNT - 1)
        yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
        sky = np.zeros((out_h, out_w, 3), dtype=np.float32)
        # Gentle diurnal light drift across the wildlife habitat
        sun_shift = np.sin(half_phase)
        sky[:, :, 0] = 31 + 18 * (yy / out_h) + 14.0 * sun_shift
        sky[:, :, 1] = 65 + 42 * (yy / out_h) + 18.0 * sun_shift
        sky[:, :, 2] = 47 + 18 * (yy / out_h) + 8.0 * sun_shift
        # Distant forest silhouettes and a softly lit clearing.
        ridge = (190 + 8 * np.sin(xx * 0.025 + phase)
                 + 3 * np.sin(xx * 0.057 + 2.0 * phase))
        forest = yy > ridge
        sky[forest] *= np.array([0.54, 0.73, 0.55], dtype=np.float32)
        sky[yy >= 252] *= np.array([0.63, 0.67, 0.48], dtype=np.float32)
        sh, sw = sprite.shape[:2]
        scale = 0.82
        nw, nh = int(sw * scale), int(sh * scale)
        dino = cv2.resize(sprite, (nw, nh), interpolation=cv2.INTER_CUBIC)
        # The animal walks in place with a gentle slow traverse and weight shift.
        x = int(round((out_w - nw) * 0.5 + 8.0 * np.sin(half_phase)))
        y = 223 + int(round(1.5 * (1.0 - np.cos(4.0 * phase)))) - nh
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(out_w, x + nw), min(out_h, y + nh)
        if x1 > x0 and y1 > y0:
            crop = dino[y0-y:y1-y, x0-x:x1-x]
            alpha = crop[:, :, 3:4].astype(np.float32) / 255.0
            sky[y0:y1, x0:x1] = sky[y0:y1, x0:x1] * (1.0 - alpha) + crop[:, :, :3] * alpha
        frame = np.clip(sky, 0, 255).astype(np.uint8)
        cv2.putText(frame, "WILDLIFE FIELD NOTES", (9, 18), cv2.FONT_HERSHEY_SIMPLEX,
                    0.31, (229, 223, 190), 1, cv2.LINE_AA)
        frames.append(frame)
    return np.asarray(frames, dtype=np.uint8)


def _dinosaur_drone_plate(asset_path, variant=0):
    """Painterly 2.5D aerial pass over the film's coastal dinosaur landscape.

    The slow camera drift is built from deterministic depth layers rather than
    a mismatched photorealistic render, so the insert belongs to this film's
    painted world while reading as a small drone move inside the CRT.
    """
    sprite = cv2.imread(asset_path, cv2.IMREAD_UNCHANGED)
    if sprite is None or sprite.ndim != 3 or sprite.shape[2] != 4:
        raise FileNotFoundError(f"Required dinosaur screen asset not found: {asset_path}")
    sprite = cv2.cvtColor(sprite, cv2.COLOR_BGRA2RGBA)
    out_w, out_h = FRAME_SIZE
    sh, sw = sprite.shape[:2]
    frames = []
    yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
    phase_arr = np.arange(FRAME_COUNT, dtype=np.float32) / (FRAME_COUNT - 1)
    for i, phase in enumerate(phase_arr):
        # A slow, loopable crane-forward / lateral camera path.
        travel = 0.5 - 0.5 * np.cos(phase * 2.0 * np.pi)
        cam_x = (travel - 0.5) * (10.0 if variant == 0 else -13.0)
        cam_y = (travel - 0.5) * 5.0
        horizon = 126 + int(round(cam_y))
        frame = np.zeros((out_h, out_w, 3), dtype=np.float32)
        sky_mix = np.clip(yy / max(1.0, float(horizon)), 0.0, 1.0)
        # Film's muted teal air over a warm, moonlit coastline.
        frame[:, :, 0] = 25 + 22 * sky_mix
        frame[:, :, 1] = 46 + 38 * sky_mix
        frame[:, :, 2] = 55 + 31 * sky_mix
        # Receding ridges move at different rates to imply aerial depth.
        for layer, (base_y, amplitude, color, speed) in enumerate((
            (horizon + 23, 5, (54, 78, 78), 0.35),
            (horizon + 50, 8, (78, 91, 76), 0.65),
            (horizon + 78, 11, (123, 112, 79), 1.0),
        )):
            ridge_x = xx + cam_x * speed
            ridge = base_y + amplitude * np.sin(ridge_x * (0.032 + layer * 0.009) + phase * np.pi * 2.0)
            mask = yy >= ridge
            frame[mask] = np.asarray(color, np.float32)
        # Sand shelves and quiet contour lines create a clear aerial perspective.
        floor = yy >= horizon + 79
        sand = np.clip((yy - (horizon + 79)) / 110.0, 0.0, 1.0)
        sand_rgb = np.stack((150 + 22 * sand, 125 + 16 * sand, 84 + 12 * sand), axis=2)
        frame[floor] = sand_rgb[floor]
        for line_y in (horizon + 100, horizon + 132, horizon + 176, horizon + 235):
            curve = line_y + 3.0 * np.sin((xx + cam_x) * 0.025 + phase * np.pi * 2.0)
            line = np.abs(yy - curve) < 0.65
            frame[line] = frame[line] * 0.88 + np.array([7.0, 5.0, 2.0], np.float32)

        # Three distant herd silhouettes follow the coast; scale encodes depth.
        for j, (depth, base_x, size) in enumerate(((0.32, 0.31, 0.12), (0.48, 0.56, 0.17), (0.68, 0.76, 0.22))):
            scale = size * (1.0 + 0.035 * np.sin(phase * np.pi * 2.0 + j))
            nw, nh = max(8, int(sw * scale)), max(8, int(sh * scale))
            dino = cv2.resize(sprite, (nw, nh), interpolation=cv2.INTER_AREA)
            x = int(out_w * base_x - nw / 2 + cam_x * (0.7 + depth))
            y = int(horizon + 62 + depth * 78 + cam_y * depth - nh * 0.72)
            x0, y0 = max(0, x), max(0, y)
            x1, y1 = min(out_w, x + nw), min(out_h, y + nh)
            if x1 <= x0 or y1 <= y0:
                continue
            crop = dino[y0-y:y1-y, x0-x:x1-x]
            alpha = crop[:, :, 3:4].astype(np.float32) / 255.0
            # Each animal's shadow anchors it to the ground plane.
            shadow_y = min(out_h - 1, y + int(nh * 0.78))
            cv2.ellipse(frame, (x + nw // 2, shadow_y), (max(4, nw // 3), max(1, nh // 16)),
                        0, 0, 360, (43, 43, 35), -1, cv2.LINE_AA)
            target = frame[y0:y1, x0:x1]
            target[:] = target * (1.0 - alpha) + crop[:, :, :3].astype(np.float32) * alpha

        # Soft atmospheric veil and subtle lens vignette keep the feed quiet.
        nx = (xx - (out_w - 1) * 0.5) / ((out_w - 1) * 0.5)
        ny = (yy - (out_h - 1) * 0.5) / ((out_h - 1) * 0.5)
        vignette = np.clip(1.0 - 0.12 * (nx * nx + ny * ny), 0.78, 1.0)
        frame *= vignette[:, :, None]
        frames.append(np.clip(frame, 0, 255).astype(np.uint8))
    return np.asarray(frames, dtype=np.uint8)


def _analog_noise_loop():
    """Low-contrast analog snow with slow roll; noise stays inside one CRT."""
    out_w, out_h = FRAME_SIZE
    frames = []
    # Small-grain source enlarges into gentle CRT texture and compresses well.
    for i in range(FRAME_COUNT):
        rng = np.random.default_rng(i % (FPS * 3))
        base = np.zeros((out_h, out_w, 3), dtype=np.uint8)
        base[:] = (22, 29, 37)
        grain = rng.integers(0, 256, (40, 30), dtype=np.uint8)
        grain = cv2.resize(grain, (out_w, out_h), interpolation=cv2.INTER_LINEAR)
        grain = (grain.astype(np.float32) - 127.5) * 0.20
        base = np.clip(base.astype(np.float32) + grain[:, :, None] * np.array([0.80, 1.0, 1.12]), 0, 255)
        roll_y = int((i * 1.7) % out_h)
        band = np.exp(-0.5 * ((yy_line(out_h) - roll_y) / 18.0) ** 2)[:, None]
        base += band[:, :, None] * np.array([14.0, 18.0, 24.0], np.float32)
        frame = np.clip(base, 0, 255).astype(np.uint8)
        frame[::2] = (frame[::2].astype(np.float32) * 0.90).astype(np.uint8)
        frames.append(frame)
    return np.asarray(frames, dtype=np.uint8)


def yy_line(height):
    """One-dimensional row coordinate helper used by the CRT roll band."""
    return np.arange(height, dtype=np.float32)


def _channel_hop_loop():
    """A playful channel surf: warm rom-com, analog snow, and wildlife."""
    out_w, out_h = FRAME_SIZE
    frames = []
    for i in range(FRAME_COUNT):
        section = (i * 3) // FRAME_COUNT
        if section == 0:
            yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
            glow = np.clip(1.0 - ((xx - out_w * .52) ** 2 / 15000 + (yy - out_h * .44) ** 2 / 26000), 0, 1)
            frame_f = np.zeros((out_h, out_w, 3), dtype=np.float32)
            frame_f[:] = [48, 32, 63]
            frame_f += glow[:, :, None] * np.array([158, 108, 83], dtype=np.float32)
            frame = np.clip(frame_f, 0, 255).astype(np.uint8)
            cv2.circle(frame, (out_w // 2 - 19, 208), 24, (37, 30, 50), -1, cv2.LINE_AA)
            cv2.circle(frame, (out_w // 2 + 19, 208), 24, (37, 30, 50), -1, cv2.LINE_AA)
            cv2.putText(frame, "TONIGHT ON LOVE TV", (12, 22), cv2.FONT_HERSHEY_SIMPLEX,
                        0.32, (255, 231, 205), 1, cv2.LINE_AA)
        elif section == 1:
            rng = np.random.default_rng(i)
            frame = rng.integers(0, 256, (out_h, out_w, 3), dtype=np.uint8)
            frame = cv2.blur(frame, (1, 3))
            for y in range(28, out_h, 41):
                if (i + y) % 3:
                    cv2.line(frame, (0, y), (out_w - 1, y), (220, 220, 220), 1)
            cv2.putText(frame, "NO SIGNAL", (64, 170), cv2.FONT_HERSHEY_SIMPLEX,
                        0.45, (255, 255, 255), 1, cv2.LINE_AA)
        else:
            frame = np.zeros((out_h, out_w, 3), dtype=np.uint8)
            frame[:, :] = [28, 58, 66]
            cv2.rectangle(frame, (0, 218), (out_w, out_h), (39, 83, 62), -1)
            for j in range(4):
                x = (j * 83 + i * 2) % (out_w + 50) - 25
                cv2.ellipse(frame, (x, 165 + 7 * (j % 2)), (28, 17), 0, 0, 360,
                            (95, 131, 86), -1, cv2.LINE_AA)
            cv2.putText(frame, "NATIONAL GEOGRAPHIC", (8, 20), cv2.FONT_HERSHEY_SIMPLEX,
                        0.27, (248, 225, 166), 1, cv2.LINE_AA)
        frames.append(np.clip(frame, 0, 255).astype(np.uint8))
    return np.asarray(frames, dtype=np.uint8)


def _romance_loop(path):
    """Frame the existing romance shot as a black-and-white portrait feed."""
    out_w, out_h = FRAME_SIZE
    raw_frames = []
    cap = cv2.VideoCapture(path)
    try:
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            h, w = bgr.shape[:2]
            crop_w = min(w, round(h * out_w / out_h))
            x0 = (w - crop_w) // 2
            crop = bgr[:, x0:x0 + crop_w]
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            gray = cv2.resize(gray, (out_w, out_h), interpolation=cv2.INTER_AREA)
            raw_frames.append(cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB))
    finally:
        cap.release()
    if not raw_frames:
        raise ValueError(f"No readable frames in the SHE romance clip: {path}")
    turnaround = max(1, len(raw_frames) - 1)
    # Play source seconds 2–7 forward during the studio check at 430–435s.
    phase = (np.arange(FRAME_COUNT) - 8 * FPS) % (2 * turnaround)
    indices = np.minimum(phase, 2 * turnaround - phase)
    return np.asarray([raw_frames[min(i, len(raw_frames) - 1)] for i in indices], dtype=np.uint8)


def _wildlife_dolly_loop(path):
    """Reframe five seconds of the film's wildlife plate for the narrow CRT."""
    out_w, out_h = 108, 320
    shot_length = 5 * FPS
    cap = cv2.VideoCapture(path)
    frames = []
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, round(11.5 * FPS))
        for index in range(shot_length):
            ok, bgr = cap.read()
            if not ok:
                raise ValueError(f"Wildlife footage ended inside the five-second shot: {path}")
            height, width = bgr.shape[:2]
            progress = index / (shot_length - 1)
            # Ease from the sunlit pagoda cap toward the walking sauropod.
            travel = progress * progress * (3.0 - 2.0 * progress)
            crop_h = round(height / (1.08 + .16 * travel))
            crop_w = round(crop_h * out_w / out_h)
            cx = width * (.655 + .136 * travel)
            cy = height * (.47 + .04 * travel)
            x = int(np.clip(cx - crop_w / 2, 0, width - crop_w))
            y = int(np.clip(cy - crop_h / 2, 0, height - crop_h))
            portrait = cv2.resize(bgr[y:y + crop_h, x:x + crop_w], (out_w, out_h),
                                  interpolation=cv2.INTER_CUBIC)
            frames.append(cv2.cvtColor(portrait, cv2.COLOR_BGR2RGB))
    finally:
        cap.release()
    # A return pass keeps the background program continuous before the studio reveal.
    loop = np.asarray(frames + frames[::-1])
    return loop[np.arange(FRAME_COUNT) % len(loop)]


def build_screens_cache(output_dir=None):
    film_dir = os.path.dirname(os.path.abspath(__file__))
    if output_dir is None:
        output_dir = os.path.join(film_dir, "cache")
    os.makedirs(output_dir, exist_ok=True)
    cache_dir = os.path.join(film_dir, "cache")
    screens_dir = os.path.join(os.path.dirname(film_dir), "assets", "screens")
    romance_path = os.path.join(screens_dir, "clip-02.mp4")
    if os.path.isfile(romance_path):
        arr_romance = _romance_loop(romance_path)
    elif os.environ.get("SHE_SCREENS_CACHE"):
        raise FileNotFoundError(f"Required romance source is missing: {romance_path}")
    else:
        print(f"[CACHE] Romance source unavailable at {romance_path}; using the coded channel loop.")
        arr_romance = _channel_hop_loop()
    arr_drone = _dinosaur_drone_plate(os.path.join(cache_dir, "flow_pokemon_dino_scaled.png"), variant=0)
    arr_wildlife = _wildlife_dolly_loop(os.path.join(screens_dir, "dino_clean_19s.mp4"))
    arr_right = _analog_noise_loop()
    
    out_npz = os.path.join(output_dir, "screens_90s.npz")
    tmp_npz = os.path.join(output_dir, ".screens_90s.tmp.npz")
    np.savez_compressed(tmp_npz, scr_left=arr_drone, scr_mid_left=arr_romance,
                        scr_mid_right=arr_wildlife, scr_right=arr_right)
    os.replace(tmp_npz, out_npz)
    print(f"[CACHE] Built dinosaur / monochrome romance / wildlife dolly / analog CRT loops: {out_npz} ({os.path.getsize(out_npz) / 1024 / 1024:.2f} MB)")
    return out_npz


if __name__ == "__main__":
    build_screens_cache()
