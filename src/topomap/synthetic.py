"""Generate synthetic SRTM tiles so the tool can run with no downloads.

The terrain is a few smooth gaussian hills on a gentle slope, with a handful
of voids (-32768) so the null-filling path is exercised. It is not real
terrain; it exists for demos and tests.
"""
import argparse
import os
import sys
import zipfile

import numpy as np

from .srtm import SRTMManager

VOID = -32768


def synthetic_elevation(size=1201, seed=0, voids=True):
    """Return a (size, size) int16 array, row 0 = northern edge."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size] / (size - 1.0)
    z = 40 + 60 * x - 30 * y  # gentle tilt
    for _ in range(6):
        cx, cy = rng.uniform(0.1, 0.9, 2)
        sx, sy = rng.uniform(0.05, 0.18, 2)
        height = rng.uniform(200, 700)
        z += height * np.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2))
    data = np.rint(z).astype(np.int16)
    if voids:
        for _ in range(5):
            r, c = rng.integers(5, size - 25, 2)
            data[r:r + 8, c:c + 8] = VOID
    return data


def write_tile(cachedir, lat, lon, size=1201, seed=0, voids=True):
    """Write `<cachedir>/N37W123.hgt.zip`-style tile; return its path."""
    os.makedirs(cachedir, exist_ok=True)
    data = synthetic_elevation(size, seed, voids)
    name = SRTMManager.filename_coords(lat, lon) + '.hgt'
    path = os.path.join(cachedir, name + '.zip')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, data.astype('>i2').tobytes())
    return path


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('lat', type=int, help='tile south-west latitude, e.g. 37')
    p.add_argument('lon', type=int, help='tile south-west longitude, e.g. -123')
    p.add_argument('--cachedir', default='cache/srtm1')
    p.add_argument('--seed', type=int, default=0)
    args = p.parse_args(argv)
    print(write_tile(args.cachedir, args.lat, args.lon, seed=args.seed))
    return 0


if __name__ == '__main__':
    sys.exit(main())
