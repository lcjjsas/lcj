# -*- coding: utf-8 -*-
"""Sub-basin maps in the layout style requested by the teacher:
satellite basemap + coloured sub-basins + area labels + streams (+ contours).
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np
import rasterio
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import geopandas as gpd
from rasterio.windows import from_bounds
from rasterio.warp import transform as warp_transform

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
RAS = os.path.join(BASE, "data", "raster")
VEC = os.path.join(BASE, "data", "vector")
SAT = os.path.join(BASE, "data", "basemap", "sat_utm45.tif")
DEM = os.path.join(BASE, "data", "dem", "toutun_dem30_utm45.tif")
FIG = os.path.join(BASE, "output", "figures")
os.makedirs(FIG, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

PALETTE = ["#e41a1c", "#4daf4a", "#377eb8", "#984ea3", "#ff7f00",
           "#ffff33", "#a65628", "#f781bf", "#999999"]


def draw_sat(ax, xlim, ylim):
    with rasterio.open(SAT) as ds:
        win = from_bounds(xlim[0], ylim[0], xlim[1], ylim[1], ds.transform)
        win = win.round_offsets().round_lengths()
        data = ds.read(window=win, boundless=True, fill_value=0)
        tr = ds.window_transform(win)
    rgb = np.transpose(data[:3], (1, 2, 0)).astype(np.float32) / 255.0
    h, w = rgb.shape[:2]
    ext = (tr.c, tr.c + tr.a * w, tr.f + tr.e * h, tr.f)
    ax.imshow(rgb, extent=ext, interpolation="bilinear", zorder=0)
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)


def setup(ax, xlim, ylim, title, sub=""):
    n = 6
    xt = np.linspace(xlim[0], xlim[1], n)
    yt = np.linspace(ylim[0], ylim[1], n)
    lons, _ = warp_transform("EPSG:32645", "EPSG:4326", list(xt), [ylim[0]] * n)
    _, lats = warp_transform("EPSG:32645", "EPSG:4326", [xlim[0]] * n, list(yt))
    ax.set_xticks(xt)
    ax.set_xticklabels([f"{v:.2f}°E" for v in lons], fontsize=8)
    ax.set_yticks(yt)
    ax.set_yticklabels([f"{v:.2f}°N" for v in lats], fontsize=8)
    ax.set_xlabel("经度", fontsize=9)
    ax.set_ylabel("纬度", fontsize=9)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    if sub:
        ax.text(0.5, -0.075, sub, transform=ax.transAxes, ha="center", fontsize=8,
                color="#333333")
    ax.tick_params(length=3, width=0.6)


def north(ax):
    ax.annotate("", xy=(0.945, 0.955), xytext=(0.945, 0.885), xycoords="axes fraction",
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.6), zorder=30)
    ax.text(0.945, 0.965, "N", transform=ax.transAxes, ha="center", va="bottom",
            fontsize=11, fontweight="bold", zorder=30,
            bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))


def scalebar(ax, xlim, km=10):
    frac = km * 1000.0 / (xlim[1] - xlim[0])
    x, y, w = 0.055, 0.035, frac
    for i in range(2):
        ax.add_patch(plt.Rectangle((x + i * w / 2, y), w / 2, 0.010,
                                   transform=ax.transAxes,
                                   fc="white" if i == 0 else "black",
                                   ec="black", lw=0.8, zorder=30))
    ax.text(x + w / 2, y + 0.014, f"{km} km", transform=ax.transAxes, fontsize=7.5,
            ha="center", zorder=31,
            bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))


def load_layers():
    basin = gpd.read_file(os.path.join(VEC, "basin.gpkg"), layer="basin")
    subs = gpd.read_file(os.path.join(VEC, "subbasin_L1.gpkg"), layer="subbasin_L1")
    streams = gpd.read_file(os.path.join(VEC, "stream_L2.gpkg"), layer="stream_L2")
    return basin, subs, streams


def sub_style(subs):
    subs = subs.copy()
    subs["color"] = [PALETTE[(i) % len(PALETTE)] for i in subs["sub_id"]]
    return subs


def fig_subbasin_sat():
    basin, subs, streams = load_layers()
    subs = sub_style(subs)
    minx, miny, maxx, maxy = basin.total_bounds
    pad = 900
    xlim, ylim = (minx - pad, maxx + pad), (miny - pad, maxy + pad)

    fig, ax = plt.subplots(figsize=(9.2, 10.4))
    draw_sat(ax, xlim, ylim)
    subs.plot(ax=ax, color=subs["color"], alpha=0.72, edgecolor="#1a1a1a",
              linewidth=0.9, zorder=5)
    streams.plot(ax=ax, color="#1e6bd6", lw=0.55, zorder=8, alpha=0.95)
    basin.boundary.plot(ax=ax, color="#111111", lw=1.9, zorder=9)
    for _, r in subs.iterrows():
        p = r.geometry.representative_point()
        ax.text(p.x, p.y, f"{r['area_km2']:.2f}", ha="center", va="center",
                fontsize=9, color="#111111", zorder=12,
                path_effects=[pe.withStroke(linewidth=2.2, foreground="white")])
    handles = [Patch(facecolor=c, edgecolor="#1a1a1a", alpha=0.72, label=f"子流域 {i}")
               for i, c in zip(subs["sub_id"], subs["color"])]
    handles.append(plt.Line2D([], [], color="#1e6bd6", lw=1.2, label="河网"))
    ax.legend(handles=handles, loc="lower right", fontsize=6.6, ncol=2,
              framealpha=0.9, title="图例", title_fontsize=7.5)
    setup(ax, xlim, ylim, "头屯河上游流域子流域划分图",
          "底图：天地图影像　子流域面积单位：km²　投影：WGS84 / UTM 45N")
    north(ax)
    scalebar(ax, xlim)
    fig.tight_layout()
    p = os.path.join(FIG, "fig3_子流域_L1.png")
    fig.savefig(p, dpi=230, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


def fig_subbasin_contour():
    basin, subs, streams = load_layers()
    subs = sub_style(subs)
    zoom = (86.93, 87.31, 43.40, 43.72)  # lon/lat window
    x0, y0 = warp_transform("EPSG:4326", "EPSG:32645", [zoom[0]], [zoom[2]])
    x1, y1 = warp_transform("EPSG:4326", "EPSG:32645", [zoom[1]], [zoom[3]])
    xlim, ylim = (x0[0], x1[0]), (y0[0], y1[0])

    with rasterio.open(DEM) as ds:
        win = from_bounds(xlim[0], ylim[0], xlim[1], ylim[1], ds.transform)
        win = win.round_offsets().round_lengths()
        dem = ds.read(1, window=win).astype("float32")
        tr = ds.window_transform(win)
    dem[dem <= -1000] = np.nan
    step = max(1, int(150 / 30))  # ~150 m for smooth contours
    dem_s = dem[::step, ::step]
    x = tr.c + (np.arange(dem_s.shape[1]) * step + step / 2) * tr.a
    y = tr.f + (np.arange(dem_s.shape[0]) * step + step / 2) * tr.e
    from scipy.ndimage import gaussian_filter
    dem_s = gaussian_filter(np.nan_to_num(dem_s, nan=np.nanmean(dem_s)), sigma=1.2)

    fig, ax = plt.subplots(figsize=(9.6, 8.2))
    ax.set_facecolor("#20242a")
    draw_sat(ax, xlim, ylim)
    subs.plot(ax=ax, color=subs["color"], alpha=0.55, edgecolor="#111111",
              linewidth=0.9, zorder=5)
    cs = ax.contour(x, y, dem_s, levels=np.arange(1100, 4600, 100), colors="#ffd400",
                    linewidths=0.45, alpha=0.95, zorder=7)
    ax.clabel(cs, levels=np.arange(1100, 4600, 100), inline=True, fontsize=4.6,
              fmt="%d", colors="#ffe066")
    streams.plot(ax=ax, color="#1e6bd6", lw=0.8, zorder=8)
    basin.boundary.plot(ax=ax, color="#111111", lw=1.8, zorder=9)
    for _, r in subs.iterrows():
        p = r.geometry.representative_point()
        if not (xlim[0] < p.x < xlim[1] and ylim[0] < p.y < ylim[1]):
            continue
        ax.text(p.x, p.y, f"{r['area_km2']:.2f}", ha="center", va="center",
                fontsize=9, color="#111111", zorder=12,
                path_effects=[pe.withStroke(linewidth=2.2, foreground="white")])
    setup(ax, xlim, ylim, "子流域与等高线（局部放大）",
          "等高距 100 m　底图：天地图影像　面积单位：km²")
    north(ax)
    scalebar(ax, xlim, km=5)
    fig.tight_layout()
    p = os.path.join(FIG, "fig7_子流域等高线.png")
    fig.savefig(p, dpi=230, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


CLEAN_PALETTE = ["#e08a3c", "#c9739b", "#cf4f3f", "#3f6fb0", "#43a9a0",
                 "#4f9b4f", "#9b5b3a", "#8a6cae", "#8f8f4a", "#6f8f9f"]


def fig_clean_subbasin():
    """Full-bleed sub-basin map in the style of the teacher's example:
    imagery + muted colour blocks + bold streams + white italic area labels."""
    import json
    basin, subs, streams = load_layers()
    subs = subs.sort_values("sub_id").reset_index(drop=True)
    subs["color"] = [CLEAN_PALETTE[i % len(CLEAN_PALETTE)] for i in range(len(subs))]

    minx, miny, maxx, maxy = basin.total_bounds
    pad_x = (maxx - minx) * 0.06
    pad_y = (maxy - miny) * 0.04
    xlim = (minx - pad_x, maxx + pad_x)
    ylim = (miny - pad_y, maxy + pad_y)

    fig = plt.figure(figsize=(8.4, 10.6), dpi=220)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    draw_sat(ax, xlim, ylim)
    subs.plot(ax=ax, color=subs["color"], alpha=0.72, edgecolor="#111111",
              linewidth=1.0, zorder=5)
    streams.plot(ax=ax, color="#2f6fd0", lw=2.4, zorder=8)
    basin.boundary.plot(ax=ax, color="#111111", lw=1.8, zorder=9)

    for _, r in subs.iterrows():
        p = r.geometry.representative_point()
        size = 10.5 if r["area_km2"] > 60 else 7.5
        ax.text(p.x, p.y, f"{r['area_km2']:.2f}", ha="center", va="center",
                fontsize=size, color="white", style="italic", weight="bold",
                zorder=12,
                path_effects=[pe.withStroke(linewidth=3.0, foreground="#1a1a1a")])

    with open(os.path.join(BASE, "data", "work", "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    x_o, y_o = meta["outlet_xy"]
    ax.plot(x_o, y_o, marker="o", ms=7, mfc="#d62728", mec="white", mew=1.2, zorder=14)
    ax.annotate("出口", (x_o, y_o), xytext=(10, -4), textcoords="offset points",
                fontsize=11, color="white", weight="bold", zorder=14,
                path_effects=[pe.withStroke(linewidth=3.0, foreground="#1a1a1a")])

    fig.savefig(os.path.join(FIG, "fig8_子流域_简洁.png"), dpi=220,
                bbox_inches="tight", pad_inches=0)
    plt.close(fig)
    print("saved fig8_子流域_简洁.png")


def fig_stations_sat():
    basin, subs, streams = load_layers()
    stations = gpd.read_file(os.path.join(VEC, "stations.gpkg"),
                             layer="stations").to_crs(32645)
    minx, miny, maxx, maxy = basin.total_bounds
    pad = 900
    xlim, ylim = (minx - pad, maxx + pad), (miny - pad, maxy + pad)

    fig, ax = plt.subplots(figsize=(9.2, 10.4))
    draw_sat(ax, xlim, ylim)
    subs.plot(ax=ax, color="#ffffff", alpha=0.10, edgecolor="#222222",
              linewidth=0.8, zorder=5)
    streams.plot(ax=ax, color="#1e6bd6", lw=0.7, zorder=8)
    basin.boundary.plot(ax=ax, color="#111111", lw=1.8, zorder=9)
    style = {"水文站": dict(marker="*", s=420, c="#d62728", edgecolors="white",
                          linewidths=1.1, zorder=26, label="水文站"),
             "水位站": dict(marker="^", s=170, c="#ff7f0e", edgecolors="white",
                          linewidths=0.9, zorder=26, label="水位站"),
             "雨量站": dict(marker="o", s=90, c="#1f77b4", edgecolors="white",
                          linewidths=0.8, zorder=26, label="雨量站")}
    for kind, kw in style.items():
        g = stations[stations["kind"] == kind]
        if len(g):
            ax.scatter(g.geometry.x, g.geometry.y, **kw)
    for _, r in stations.iterrows():
        ax.annotate(r["code"], (r.geometry.x, r.geometry.y), xytext=(5, 4),
                    textcoords="offset points", fontsize=6.6, zorder=27,
                    path_effects=[pe.withStroke(linewidth=1.8, foreground="white")])
    ax.legend(loc="lower right", fontsize=8, framealpha=0.9, title="站点类型",
              title_fontsize=8)
    setup(ax, xlim, ylim, "头屯河上游流域水文自动测报站网布设图",
          f"水文站 1 处、水位站 3 处、雨量站 {int((stations['kind']=='雨量站').sum())} 处"
          "　底图：天地图影像")
    north(ax)
    scalebar(ax, xlim)
    fig.tight_layout()
    p = os.path.join(FIG, "fig6_站网布设.png")
    fig.savefig(p, dpi=230, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


if __name__ == "__main__":
    fig_subbasin_sat()
    fig_subbasin_contour()
    fig_stations_sat()
    fig_clean_subbasin()



