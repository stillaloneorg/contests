"""Planet-check recipe at 512 px; tables contain Sun and named planet rows.

Each table has one (RA degrees, declination degrees, north-pole angle degrees)
row per input frame. sun_centre returns (centre, ring radius), and drift_rotation
returns the pilot's rotation, speed, displacement and correlation peak record.
"""
import json
from pathlib import Path
import time
import urllib.parse
import urllib.request

import numpy as np
from PIL import Image
from scipy import ndimage

CODES = {'Mercury': '199', 'Venus': '299', 'Mars': '499', 'Jupiter': '599', 'Saturn': '699'}


def _array(frame):
    if isinstance(frame, (str, Path)):
        with Image.open(frame) as image:
            return np.asarray(image.convert('L'), dtype=float)
    return np.asarray(frame, dtype=float)


def sun_centre(frame):
    a = _array(frame)
    c = np.array(a.shape[::-1]) / 2
    for half in (30, 16):
        x0, y0 = int(c[0] - half), int(c[1] - half)
        w = a[y0:y0 + 2 * half, x0:x0 + 2 * half]
        ys, xs = np.nonzero(w >= 200)
        if not len(xs):
            raise ValueError('no drawn solar ring')
        c = np.array([xs.mean() + x0, ys.mean() + y0])
    r = np.median(np.hypot(xs + x0 - c[0], ys + y0 - c[1]))
    return c, float(r)


def horizons(body, jds):
    body = CODES.get(body, '10' if body == 'Sun' else body)
    opts = dict(format='json', COMMAND=f"'{body}'", CENTER="'500@-21'",
                EPHEM_TYPE="'OBSERVER'", TLIST_TYPE="'JD'", TIME_TYPE="'UT'",
                TLIST="'" + ' '.join(f'{x:.6f}' for x in jds) + "'",
                QUANTITIES="'2,17'", ANG_FORMAT="'DEG'", CSV_FORMAT="'YES'", EXTRA_PREC="'YES'")
    request = urllib.request.Request(
        'https://ssd.jpl.nasa.gov/api/horizons.api?' + urllib.parse.urlencode(opts),
        headers={'User-Agent': 'Still Alone solar research/1.0'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                result = json.loads(response.read())['result']
            rows = result[result.index('$$SOE') + 5:result.index('$$EOE')].strip().splitlines()
            table = [tuple(float(x) for x in row.split(',')[3:6]) for row in rows]
            if len(table) != len(jds):
                raise ValueError('incomplete Horizons table')
            return table
        except OSError:
            if attempt == 2:
                raise
        finally:
            time.sleep(3)


def drift_rotation(frame_a, frame_b, centre_a, sun_a, sun_b, hours):
    yy, xx = np.mgrid[:512, :512]

    def prep(frame, centre):
        im = _array(frame)
        hp = im - ndimage.median_filter(im, 7)
        r = np.hypot(xx - centre[0], yy - centre[1])
        hp[(r < 70) | (r > 235)] = 0
        return np.clip(hp, 0, 60)

    A = prep(frame_a, centre_a)
    B = prep(frame_b, sun_centre(frame_b)[0].round(2))
    X = np.fft.fft2(A) * np.conj(np.fft.fft2(B))
    X /= np.abs(X) + 1e-9
    cc = np.fft.fftshift(np.real(np.fft.ifft2(X)))
    cy, cx = 256, 256
    cc[cy - 3:cy + 4, cx - 3:cx + 4] = 0
    py, px = np.unravel_index(cc.argmax(), cc.shape)
    w = cc[py - 1:py + 2, px - 1:px + 2]
    oy, ox = ndimage.center_of_mass(w)
    shift = np.array([-(px - 1 + ox - cx), -(py - 1 + oy - cy)])
    (ra1, de1, P), (ra2, de2, _) = sun_a, sun_b
    dE = ((ra2 - ra1 + 180) % 360 - 180) * np.cos(np.radians(de1))
    dN = de2 - de1
    Pr = np.radians(P)
    Es = dE * np.cos(Pr) - dN * np.sin(Pr)
    Ns = dE * np.sin(Pr) + dN * np.cos(Pr)
    pred = np.array([Es, Ns]) / np.hypot(Es, Ns)
    ang_pred = np.degrees(np.arctan2(pred[1], pred[0]))
    ang_meas = np.degrees(np.arctan2(shift[1], shift[0]))
    return dict(rot_drift=round(float((ang_meas - ang_pred + 180) % 360 - 180), 2),
                speed_px_h=round(float(np.hypot(*shift) / hours), 3),
                shift=shift.round(2).tolist(), peak=float(cc.max()))


def predict(sun, planet, centre, rot_drift, scale=112.95):
    ra_s, de_s, P = sun
    ra_p, de_p, _ = planet
    dE = ((ra_p - ra_s + 180) % 360 - 180) * np.cos(np.radians(de_s)) * 3600
    dN = (de_p - de_s) * 3600
    T = np.radians(P + rot_drift)
    Es = dE * np.cos(T) - dN * np.sin(T)
    Ns = dE * np.sin(T) + dN * np.cos(T)
    return np.array([centre[0] - Es / scale, centre[1] - Ns / scale])


def overlay_tracks(frames, jds, tables):
    if not tables:
        return []
    if len(frames) != len(jds) or len(tables['Sun']) != len(frames):
        raise ValueError('incomplete overlay inputs')
    centres = [sun_centre(frame)[0].round(2) for frame in frames]
    middle = len(frames) // 2
    drift = drift_rotation(frames[0], frames[middle], centres[0],
                           tables['Sun'][0], tables['Sun'][middle],
                           (jds[middle] - jds[0]) * 24)['rot_drift']
    if not np.isfinite(drift):
        raise ValueError('stellar drift is not measurable')
    overlays = []
    for name in CODES:
        if name not in tables:
            continue
        if len(tables[name]) != len(frames):
            raise ValueError('incomplete planet table')
        track = {}
        for i, (sun, planet, centre) in enumerate(zip(tables['Sun'], tables[name], centres)):
            x, y = predict(sun, planet, centre, drift)
            if 0 <= x < 512 and 0 <= y < 512:
                track[str(i)] = [float(x), float(y)]
        if track:
            overlays.append({'object': name, 'track': track})
    return overlays
