# -*- coding: utf-8 -*-
"""Fetch Tianditu satellite tiles for the basin and save a georeferenced mosaic.

Tiles are stitched in Web Mercator (EPSG:3857) and then warped to UTM 45N so
they can be drawn together with the DEM / sub-basin layers.
"""
import io
import math
import os
import ssl
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image
import rasterio
from rasterio.transform import from_origin

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
OUT = os.path.join(BASE, "data", "basemap")
os.makedirs(OUT, exist_ok=True)

TK = "f1a5b2c434607d3ebf3552166c3b4dc3"
Z = 13
W, E, S, N = 86.55, 87.42, 43.05, 43.88
LAYER = "img_w"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def deg2num(lon, lat, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat)))
         / math.pi) / 2.0 * n
    return x, y


def fetch(x, y):
    url = (f"https://t{(x + y) % 8}.tianditu.gov.cn/DataServer?"
           f"T={LAYER}&X={x}&Y={y}&L={Z}&tk={TK}")
    for _ in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                        timeout=30, context=ctx) as r:
                return Image.open(io.BytesIO(r.read())).convert("RGB")
        except Exception:  # noqa: BLE001
            time.sleep(0.6)
    return None


def main():
    x0, y0 = deg2num(W, N, Z)
    x1, y1 = deg2num(E, S, Z)
    x0, y0, x1, y1 = int(math.floor(x0)), int(math.floor(y0)), int(math.ceil(x1)), int(math.ceil(y1))
    cols, rows = x1 - x0 + 1, y1 - y0 + 1
    print(f"tiles {cols} x {rows} = {cols*rows}")

    canvas = Image.new("RGB", (cols * 256, rows * 256), (30, 30, 30))
    done = [0]

    def work(xy):
        xi, yi = xy
        t = fetch(xi, yi)
        if t is not None:
            canvas.paste(t, ((xi - x0) * 256, (yi - y0) * 256))
            done[0] += 1
        return t is not None

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(work, [(x0 + i, y0 + j) for j in range(rows) for i in range(cols)]))
    print(f"got {done[0]}/{cols*rows} tiles in {time.time()-t0:.0f}s")

    # Web Mercator bounds of the mosaic
    n = 2 ** Z
    left = x0 / n * 2 * 20037508.342789244 - 20037508.342789244
    right = (x1 + 1) / n * 2 * 20037508.342789244 - 20037508.342789244

    def merc_y(y):
        return 20037508.342789244 - y / n * 2 * 20037508.342789244
    top, bottom = merc_y(y0), merc_y(y1 + 1)

    arr = np.array(canvas)
    tmp = os.path.join(OUT, "sat_3857.tif")
    tr = from_origin(left, top, (right - left) / arr.shape[1], (top - bottom) / arr.shape[0])
    with rasterio.open(tmp, "w", driver="GTiff", width=arr.shape[1], height=arr.shape[0],
                       count=3, dtype="uint8", crs="EPSG:3857", transform=tr,
                       tiled=True, compress="deflate") as ds:
        for i in range(3):
            ds.write(arr[:, :, i], i + 1)
    print("wrote", tmp, arr.shape)

    out = os.path.join(OUT, "sat_utm45.tif")
    import subprocess
    gdalwarp = r"C:\Program Files\QGIS 3.44.15\bin\gdalwarp.exe"
    subprocess.run([gdalwarp, "-q", "-overwrite", "-t_srs", "EPSG:32645",
                    "-tr", "12", "12", "-r", "cubic", "-of", "GTiff",
                    "-co", "COMPRESS=DEFLATE", "-co", "TILED=YES", tmp, out], check=True)
    print("wrote", out, os.path.getsize(out) / 1e6, "MB")


if __name__ == "__main__":
    main()
