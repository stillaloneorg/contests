"""The pilot's label blanking, relative times and common JPEG encoding."""
import datetime
import io
import json

import numpy as np
from PIL import Image


def load_original(path):
    with Image.open(path) as image:
        a = np.asarray(image.convert('L'), dtype=np.float32).copy()
    a[480:, :190] = np.median(a[:8, :8])
    return a


def hours(filenames):
    stamps = [datetime.datetime.strptime(str(f).rsplit('/', 1)[-1][:13], '%Y%m%d_%H%M')
              for f in filenames]
    return [round((t - stamps[0]).total_seconds() / 3600, 4) for t in stamps]


def frame_names(n):
    return [f'frame_{i:03d}.jpg' for i in range(n)]


def encode(frame_array):
    out = io.BytesIO()
    Image.fromarray(np.uint8(np.clip(np.rint(frame_array), 0, 255)), 'L').save(
        out, format='JPEG', quality=95)
    return out.getvalue()


def times_json(names, hours):
    return json.dumps({n: round(float(t), 4) for n, t in zip(names, hours)}, indent=1).encode('utf-8')
