"""Project the animated mushroom mattes onto the visible dune."""

import cv2
import numpy as np

from she_film import clock


def projection_vector(root_x, light):
    """Ground-plane displacement per pixel of object height in the camera view."""
    light_x, altitude = light
    low = float(np.clip(1 - altitude / 400, 0, 1))
    forward = .17 + .39 * low
    # Rays diverge away from the lamp's projected position on the horizon.
    side = float(np.clip((root_x - light_x) / 780, -1.2, 1.2)) * (.30 + .64 * low)
    return side, forward, low


def _project(stand, light):
    sprite, left, top, _, _ = stand[:5]
    height, width = sprite.shape[:2]
    root = stand[6]
    stretch = .83
    center = left + width * .5
    side, forward, low = projection_vector(center, light)
    # Match the buried baseline used by the compositor. Pixels below the
    # dune cannot cast a shadow.
    visible_height = min(height, max(1, root - (top + int(height * .07)) + 1))
    reach = side * (visible_height - 1)
    softness = 3.1 + 3.0 * low
    padding = round(4 * softness)
    x0 = max(0, int(center - width * stretch / 2 + min(0, reach)) - padding)
    x1 = min(clock.WIDTH, int(center + width * stretch / 2 + max(0, reach)) + padding)
    y0 = max(0, int(root) - padding)
    y1 = min(clock.HORIZON, int(root + (visible_height - 1) * forward) + padding)
    if x1 <= x0 or y1 <= y0:
        return None

    transform = np.float32([
        [stretch, -side, center - width * stretch / 2 + reach - x0],
        [0, -forward, root + (visible_height - 1) * forward - y0],
    ])
    alpha = np.ascontiguousarray(sprite[:visible_height, :, 3])
    sharp = cv2.warpAffine(alpha, transform, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    soft = cv2.GaussianBlur(sharp, (0, 0), softness)
    near = cv2.GaussianBlur(sharp, (0, 0), 1.25)
    distance = np.clip((np.arange(y0, y1, dtype=np.float32) - root) / max(18, visible_height * forward), 0, 1)[:, None]
    # A narrow contact end and softer cap shadows as they move away from the root.
    blur_mix = np.sqrt(distance)
    shade = (near * (1 - blur_mix) + soft * blur_mix) * (1 - .38 * distance)
    return x0, y0, shade


def shadow_matte(plates, stands, t, colony_alpha, protect_actors=False):
    """Return land-only cast shade. The film compositor draws the actors afterward."""
    sun, moon = clock.sun(t), clock.moon(t)
    light = sun or moon
    matte = np.zeros((clock.HORIZON, clock.WIDTH), dtype=np.float32)
    if light is None or colony_alpha <= 0:
        return matte

    day, _, night = clock.sky_weights(t)
    visible_lamp = clock.smooth((light[1] + 18.0) / 77.0)
    direct = (.37 + .10 * day) if sun else (.19 + .06 * night)
    for stand in stands:
        # Old pre-lifecycle plates can return a five-item stand without a ground anchor.
        if len(stand) < 7:
            continue
        projected = _project(stand, light)
        if projected is None:
            continue
        x, y, shade = projected
        region = matte[y:y+shade.shape[0], x:x+shade.shape[1]]
        np.maximum(region, shade * (stand[4] * direct * visible_lamp * colony_alpha), out=region)

    if protect_actors:
        for sprite, x, y, *_ in stands:
            height, width = sprite.shape[:2]
            y += int(height * .07)
            x0, x1 = max(0, x), min(clock.WIDTH, x + width)
            y0, y1 = max(0, y), min(clock.HORIZON, y + height)
            if x1 > x0 and y1 > y0:
                matte[y0:y1, x0:x1] *= 1 - sprite[y0-y:y1-y, x0-x:x1-x, 3]

    matte *= plates["land"][:clock.HORIZON]
    matte[-10:] *= np.linspace(1, 0, 10, dtype=np.float32)[:, None]
    return matte


def apply(frame, matte, t):
    """Apply the cast shadow in place, leaving the sky and water as rendered."""
    rows = np.flatnonzero(matte.max(axis=1) > .001)
    if not len(rows):
        return
    band = slice(rows[0], rows[-1] + 1)
    _, _, night = clock.sky_weights(t)
    tint = np.float32([1 - .25 * night, .86, .73 + .17 * night])
    frame[band] = frame[band] * (1 - matte[band, :, None] * tint)
