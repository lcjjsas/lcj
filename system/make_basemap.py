# -*- coding: utf-8 -*-
"""把 DEM 渲染成 Web 一张图的底图（晕渲 + 高程配色 + 河网 + 流域边界）。"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LightSource
from rasterio.windows import from_bounds

BASE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(BASE)
RAS = os.path.join(PROJ, "data", "raster")
IMG = os.path.join(BASE, "static", "img")
os.makedirs(IMG, exist_ok=True)

CMAP = plt.get_cmap("gist_earth")


def main():
    with rasterio.open(os.path.join(RAS, "filled_dem.tif")) as ds:
        dem = ds.read(1).astype("float32")
        tr = ds.transform
        prof = ds.profile
    with rasterio.open(os.path.join(RAS, "basin_mask.tif")) as ds:
        basin = ds.read(1) > 0.5
    with rasterio.open(os.path.join(RAS, "stream_L2.tif")) as ds:
        stream = ds.read(1) > 0

    rows, cols = prof["height"], prof["width"]
    rr, cc = np.where(basin)
    pad = 120
    r0, r1 = max(0, rr.min() - pad), min(rows, rr.max() + pad)
    c0, c1 = max(0, cc.min() - pad), min(cols, cc.max() + pad)

    dem = dem[r0:r1, c0:c1]
    basin = basin[r0:r1, c0:c1]
    stream = stream[r0:r1, c0:c1]
    dem = np.where(basin, dem, np.nan)

    z = np.nan_to_num(dem, nan=float(np.nanmean(dem)))
    ls = LightSource(azdeg=315, altdeg=45)
    rgb = ls.shade(z, cmap=CMAP, blend_mode="soft", vert_exag=2.5,
                   dx=abs(tr.a), dy=abs(tr.e),
                   vmin=float(np.nanmin(dem)), vmax=float(np.nanmax(dem)))
    rgb = rgb[..., :3]
    # 流域外淡化成灰白，突出分析范围
    rgb[~basin] = rgb[~basin] * 0.35 + 0.62
    rgb[stream] = np.array([0.10, 0.38, 0.75])

    out = os.path.join(IMG, "dem_basin.png")
    plt.imsave(out, rgb)

    x_min = tr.c + c0 * tr.a
    x_max = tr.c + c1 * tr.a
    y_max = tr.f + r0 * tr.e
    y_min = tr.f + r1 * tr.e
    meta = dict(xmin=x_min, xmax=x_max, ymin=min(y_min, y_max), ymax=max(y_min, y_max),
                width=int(c1 - c0), height=int(r1 - r0),
                crs="EPSG:32645", image="static/img/dem_basin.png")
    with open(os.path.join(BASE, "static", "img", "basemap.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("saved", out, rgb.shape, meta)


if __name__ == "__main__":
    main()
