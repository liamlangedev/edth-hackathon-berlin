#!/usr/bin/env python3
"""Pre-fetch the sector's satellite tiles into src/dashboard/tiles/ (Python 3.9+, stdlib only).

Run once while online:   python3 src/dashboard/tools/fetch_tiles.py
The dashboard then finds tiles/manifest.json and uses only these local tiles, so in the
field no map request leaves the machine. `--clear` removes the cache again (back to online imagery).
The manifest is a tracked file that ships empty; do not commit it after fetching.

Check the imagery provider's terms before caching tiles in bulk for offline use.
"""
import argparse
import json
import math
import os
import shutil
import sys
import time
import urllib.request

URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
# Sector KESTREL (config.js SECTOR) with a margin: south, west, north, east.
SECTOR_BBOX = (51.93, 12.80, 52.12, 13.21)
EMPTY_MANIFEST = '{"minZoom": null, "maxZoom": null, "tiles": 0}\n'


def tile_xy(lat, lon, z):
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def main():
    ap = argparse.ArgumentParser(description="Cache satellite tiles for offline use")
    ap.add_argument("--zoom-min", type=int, default=9)
    ap.add_argument("--zoom-max", type=int, default=15, help="15 is about 3 m per pixel; each level more is 4x the tiles")
    ap.add_argument("--bbox", type=float, nargs=4, default=SECTOR_BBOX, metavar=("SOUTH", "WEST", "NORTH", "EAST"))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tiles"))
    ap.add_argument("--delay", type=float, default=0.05, help="pause between requests [s]")
    ap.add_argument("--clear", action="store_true", help="delete the cached tiles and reset the manifest")
    args = ap.parse_args()
    south, west, north, east = args.bbox
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    if args.clear:
        for name in os.listdir(out):
            if name.isdigit():
                shutil.rmtree(os.path.join(out, name))
        with open(os.path.join(out, "manifest.json"), "w") as f:
            f.write(EMPTY_MANIFEST)
        print("tile cache cleared: %s" % out)
        return 0

    jobs = []
    for z in range(args.zoom_min, args.zoom_max + 1):
        x0, y0 = tile_xy(north, west, z)
        x1, y1 = tile_xy(south, east, z)
        jobs += [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    print("%d tiles, zoom %d-%d -> %s" % (len(jobs), args.zoom_min, args.zoom_max, out))

    done = failed = 0
    for i, (z, x, y) in enumerate(jobs, 1):
        path = os.path.join(out, str(z), str(x), "%d.jpg" % y)
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            try:
                req = urllib.request.Request(URL.format(z=z, x=x, y=y), headers={"User-Agent": "tile-prefetch/1.0"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = r.read()
                with open(path + ".part", "wb") as f:
                    f.write(data)
                os.replace(path + ".part", path)
                time.sleep(args.delay)
            except Exception as err:  # keep going; a rerun fetches what is missing
                failed += 1
                print("  failed %d/%d/%d: %s" % (z, x, y, err), file=sys.stderr)
                continue
        done += 1
        if i % 100 == 0 or i == len(jobs):
            print("  %d/%d" % (i, len(jobs)))

    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump({"minZoom": args.zoom_min, "maxZoom": args.zoom_max, "bbox": list(args.bbox), "tiles": done,
                   "source": "Esri World Imagery", "fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, f)
    print("done: %d cached, %d failed" % (done, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
