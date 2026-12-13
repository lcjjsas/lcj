# -*- coding: utf-8 -*-
"""Compare candidate outlet points for the Toutun main stem.

Draws the hillshade, the drainage network above a low threshold and the
catchment outline of every candidate so the right river can be identified.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LightSource
from rasterio.warp import transform as wt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro_core as hc  # noqa: E402

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
RAS = os.path.join(BASE, "data", "raster")
FIG = os.path.join(BASE, "output", "figures")
os.makedirs(FIG, exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

CANDIDATES = [
    ("A 86.856E 43.600N", 86.856, 43.600),
    ("B 86.795E 43.550N", 86.795, 43.550),
    ("C 86.983E 43.500N", 86.983, 43.500),
    ("D 87.050E 43.600N", 87.050, 43.600),
]


def main():
    with rasterio.open(os.path.join(RAS, "filled_dem.tif")) as ds:
        dem = ds.read(1).astype("float32")
        tr, prof = ds.transform, ds.profile
    with rasterio.open(os.path.join(RAS, "flowdir.tif")) as ds:
        fdir = ds.read(1).reshape(-1).astype("int8")
    with rasterio.open(os.path.join(RAS, "flowacc.tif")) as ds:
        acc = ds.read(1).reshape(-1).astype("float64")
    rows, cols = prof["height"], prof["width"]
    cell = abs(tr.a) * abs(tr.e) / 1e6

    ext = (tr.c, tr.c + tr.a * cols, tr.f + tr.e * rows, tr.f)
    ls = LightSource(azdeg=315, altdeg=45)
    hs = ls.hillshade(np.nan_to_num(dem, nan=np.nanmean(dem)), vert_exag=2,
                      dx=abs(tr.a), dy=abs(tr.e))
    stream = (acc.reshape(rows, cols) > 120 / cell).astype("float32")

    fig, ax = plt.subplots(figsize=(11, 12))
    ax.imshow(hs, cmap="gray", extent=ext)
    ax.imshow(np.where(stream > 0, 1, np.nan), cmap="Blues", extent=ext, alpha=0.9)
    colors = ["#d62728", "#2ca02c", "#9467bd", "#ff7f0e"]
    for (label, lon, lat), col in zip(CANDIDATES, colors):
        xs, ys = wt("EPSG:4326", "EPSG:32645", [lon], [lat])
        c = int((xs[0] - tr.c) / tr.a)
        r = int((ys[0] - tr.f) / tr.e)
        if not (0 <= r < rows and 0 <= c < cols):
            print(label, "outside")
            continue
        idx = r * cols + c
        mask = hc.upstream_mask(fdir, idx, cols, rows)
        area = mask.sum() * cell
        arr = np.where(mask.reshape(rows, cols), 1.0, np.nan)
        ax.contour(arr, levels=[0.5], colors=[col], linewidths=1.6,
                   extent=ext, origin="upper")
        ax.plot(xs[0], ys[0], "o", color=col, ms=7, mec="white", mew=1.0)
        ax.annotate(f"{label}  {area:.0f} km2", (xs[0], ys[0]),
                    xytext=(6, 6), textcoords="offset points", color=col,
                    fontsize=8, fontweight="bold",
                    bbox=dict(fc="white", ec=col, lw=0.6, alpha=0.85))
        print(f"{label}: {area:.1f} km2")
    ax.set_xlim(ext[0], ext[0] + 0.95 * (ext[1] - ext[0]))
    ax.set_ylim(ext[2] + 0.05 * (ext[3] - ext[2]), ext[3] - 0.55 * (ext[3] - ext[2]))
    ax.set_title("候选出口断面对比（红色A/绿色B/紫色C/橙色D）", fontsize=12)
    ax.set_xlabel("UTM 45N 东坐标 / m")
    ax.set_ylabel("UTM 45N 北坐标 / m")
    fig.tight_layout()
    p = os.path.join(FIG, "_outlet_candidates.png")
    fig.savefig(p, dpi=150, bbox_inches="tight")
    print("saved", p)


if __name__ == "__main__":
    main()
