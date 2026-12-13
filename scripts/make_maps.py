# -*- coding: utf-8 -*-
"""Cartographic outputs for the Toutun River basin course design."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LightSource, BoundaryNorm, ListedColormap
from matplotlib.cm import ScalarMappable as SM
from matplotlib.patches import Rectangle
import geopandas as gpd
from rasterio.warp import transform as warp_transform

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
RAS = os.path.join(BASE, "data", "raster")
VEC = os.path.join(BASE, "data", "vector")
FIG = os.path.join(BASE, "output", "figures")
os.makedirs(FIG, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

DEM_CMAP = ListedColormap([
    "#2d6a4f", "#40916c", "#74c69d", "#b7e4c7", "#e9f5db",
    "#f6f1d3", "#e3c98b", "#c9a227", "#a4763c", "#7f5539", "#f4f4f4"])


def read(path):
    with rasterio.open(path) as ds:
        return ds.read(1).astype("float32"), ds.transform, ds.profile


def load_view():
    tr = None
    with rasterio.open(os.path.join(RAS, "filled_dem.tif")) as ds:
        tr = ds.transform
    basin = gpd.read_file(os.path.join(VEC, "basin.gpkg"), layer="basin")
    minx, miny, maxx, maxy = basin.total_bounds
    pad = 1200.0
    return (minx - pad, maxx + pad, miny - pad, maxy + pad), tr, basin


def fmt_lon(v):
    return f"{v:.2f}°E"


def fmt_lat(v):
    return f"{v:.2f}°N"


def setup(ax, xlim, ylim, title, sub=""):
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
    n = 6
    xt = np.linspace(xlim[0], xlim[1], n)
    yt = np.linspace(ylim[0], ylim[1], n)
    lons, _ = warp_transform("EPSG:32645", "EPSG:4326", list(xt), [ylim[0]] * n)
    _, lats = warp_transform("EPSG:32645", "EPSG:4326", [xlim[0]] * n, list(yt))
    ax.set_xticks(xt)
    ax.set_xticklabels([fmt_lon(v) for v in lons], fontsize=8)
    ax.set_yticks(yt)
    ax.set_yticklabels([fmt_lat(v) for v in lats], fontsize=8)
    ax.set_xlabel("经度", fontsize=9)
    ax.set_ylabel("纬度", fontsize=9)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    if sub:
        ax.text(0.5, -0.075, sub, transform=ax.transAxes, ha="center", fontsize=8,
                color="#444444")
    ax.tick_params(length=3, width=0.6)
    for s in ax.spines.values():
        s.set_linewidth(0.8)


def north(ax):
    ax.annotate("", xy=(0.94, 0.955), xytext=(0.94, 0.88), xycoords="axes fraction",
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.6),
                zorder=30)
    ax.text(0.94, 0.965, "N", transform=ax.transAxes, ha="center", va="bottom",
            fontsize=11, fontweight="bold", zorder=30)


def scalebar(ax, xlim, km=10):
    frac = km * 1000.0 / (xlim[1] - xlim[0])
    x, y, w = 0.055, 0.045, frac
    for i in range(2):
        ax.add_patch(Rectangle((x + i * w / 2, y), w / 2, 0.010, transform=ax.transAxes,
                               fc="white" if i == 0 else "black", ec="black",
                               lw=0.8, zorder=30))
    ax.text(x + w / 2, y + 0.014, f"{km} km", transform=ax.transAxes, fontsize=7.5,
            ha="center", zorder=31)


def hillshade_rgba(dem, mask, cmap=DEM_CMAP, ve=2.0, dx=30, dy=30):
    z = np.nan_to_num(dem, nan=float(np.nanmean(dem)))
    ls = LightSource(azdeg=315, altdeg=45)
    rgb = ls.shade(z, cmap=cmap, blend_mode="overlay", vert_exag=ve, dx=dx, dy=dy,
                   vmin=float(np.nanmin(dem)), vmax=float(np.nanmax(dem)))
    rgb = rgb[..., :3]
    alpha = np.where(mask, 0.0, 1.0)
    return np.dstack([rgb, alpha])


def fig_overview():
    dem, tr, prof = read(os.path.join(RAS, "filled_dem.tif"))
    basin_r, _, _ = read(os.path.join(RAS, "basin_mask.tif"))
    rows, cols = prof["height"], prof["width"]
    xlim, _, basin = load_view()
    fig, ax = plt.subplots(figsize=(8.6, 9.4))
    ls = LightSource(azdeg=315, altdeg=45)
    hs = ls.hillshade(np.nan_to_num(dem, nan=np.nanmean(dem)), vert_exag=3,
                      dx=abs(tr.a), dy=abs(tr.e))
    ext = (tr.c, tr.c + tr.a * cols, tr.f + tr.e * rows, tr.f)
    ax.imshow(hs, cmap="gray", extent=ext, vmin=0, vmax=1)
    basin.plot(ax=ax, fc="#d62728", ec="#7a0026", lw=1.6, alpha=0.45)
    basin.boundary.plot(ax=ax, color="#7a0026", lw=1.6)
    setup(ax, (tr.c, tr.c + tr.a * cols), (tr.f + tr.e * rows, tr.f),
          "头屯河上游流域在 DEM 范围内的位置", "红区为提取的流域范围")
    north(ax)
    scalebar(ax, (tr.c, tr.c + tr.a * cols), km=20)
    fig.tight_layout()
    p = os.path.join(FIG, "fig0_流域位置.png")
    fig.savefig(p, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


def fig_dem():
    dem, tr, prof = read(os.path.join(RAS, "filled_dem.tif"))
    basin_r, _, _ = read(os.path.join(RAS, "basin_mask.tif"))
    rows, cols = prof["height"], prof["width"]
    xlim, _, basin = load_view()
    rgba = hillshade_rgba(dem, basin_r < 0.5)
    fig, ax = plt.subplots(figsize=(8.6, 9.6))
    ax.imshow(rgba, extent=(tr.c, tr.c + tr.a * cols, tr.f + tr.e * rows, tr.f))
    st = gpd.read_file(os.path.join(VEC, "stream_L2.gpkg"), layer="stream_L2")
    st.plot(ax=ax, color="#1d3557", lw=0.55, alpha=0.85)
    basin.boundary.plot(ax=ax, color="#7a0026", lw=1.5)
    sm = SM(cmap=DEM_CMAP, norm=plt.Normalize(vmin=float(np.nanmin(dem[basin_r > 0.5])),
                                              vmax=float(np.nanmax(dem[basin_r > 0.5]))))
    cb = fig.colorbar(sm, ax=ax, shrink=0.62, pad=0.02)
    cb.set_label("高程 / m", fontsize=9)
    setup(ax, xlim[:2], xlim[2:], "头屯河上游流域数字高程模型（DEM）晕渲图",
          "数据：Copernicus DEM 30 m　投影：WGS84 / UTM 45N")
    north(ax)
    scalebar(ax, xlim)
    fig.tight_layout()
    p = os.path.join(FIG, "fig1_DEM晕渲.png")
    fig.savefig(p, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


def fig_slope_aspect():
    slope, tr, prof = read(os.path.join(RAS, "slope_deg.tif"))
    aspect, _, _ = read(os.path.join(RAS, "aspect_deg.tif"))
    basin_r, _, _ = read(os.path.join(RAS, "basin_mask.tif"))
    rows, cols = prof["height"], prof["width"]
    xlim, _, basin = load_view()
    ext = (tr.c, tr.c + tr.a * cols, tr.f + tr.e * rows, tr.f)
    mask = np.ma.masked_where(basin_r < 0.5, slope)
    amask = np.ma.masked_where(basin_r < 0.5, aspect)

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 8.6))
    im0 = axes[0].imshow(mask, cmap="YlOrRd", extent=ext, vmin=0, vmax=60)
    fig.colorbar(im0, ax=axes[0], shrink=0.6, pad=0.02).set_label("坡度 / °", fontsize=9)
    setup(axes[0], xlim[:2], xlim[2:], "(a) 坡度分布")

    cmap = ListedColormap(["#8ecae6", "#219ebc", "#90be6d", "#386641", "#ffb703",
                           "#fb8500", "#d62828", "#9d0208", "#adb5bd"])
    bounds = [0, 22.5, 67.5, 112.5, 157.5, 202.5, 247.5, 292.5, 337.5, 360]
    im1 = axes[1].imshow(amask, cmap=cmap, norm=BoundaryNorm(bounds, cmap.N), extent=ext)
    cb = fig.colorbar(im1, ax=axes[1], shrink=0.6, pad=0.02,
                      ticks=[0, 45, 90, 135, 180, 225, 270, 315, 360])
    cb.set_label("坡向 / °", fontsize=9)
    setup(axes[1], xlim[:2], xlim[2:], "(b) 坡向分布")
    axes[1].set_ylabel("")
    for a in axes:
        basin.boundary.plot(ax=a, color="#7a0026", lw=1.1)
        north(a)
    fig.suptitle("头屯河上游流域坡度与坡向图", fontsize=14, fontweight="bold")
    fig.tight_layout()
    p = os.path.join(FIG, "fig2_坡度坡向.png")
    fig.savefig(p, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


def fig_stream():
    st = gpd.read_file(os.path.join(VEC, "stream_L2.gpkg"), layer="stream_L2")
    basin = gpd.read_file(os.path.join(VEC, "basin.gpkg"), layer="basin")
    dem, tr, prof = read(os.path.join(RAS, "filled_dem.tif"))
    basin_r, _, _ = read(os.path.join(RAS, "basin_mask.tif"))
    rows, cols = prof["height"], prof["width"]
    xlim, _, _ = load_view()
    rgba = hillshade_rgba(dem, basin_r < 0.5, ve=1.5)
    fig, ax = plt.subplots(figsize=(8.6, 9.6))
    ax.imshow(rgba, extent=(tr.c, tr.c + tr.a * cols, tr.f + tr.e * rows, tr.f))
    colors = {1: "#9ecae1", 2: "#6baed6", 3: "#4292c6", 4: "#2171b5", 5: "#08519c"}
    for order, grp in st.groupby("strahler"):
        grp.plot(ax=ax, color=colors.get(int(order), "#08306b"),
                 lw=0.35 + 0.55 * int(order), label=f"{int(order)} 级")
    basin.boundary.plot(ax=ax, color="#7a0026", lw=1.5)
    ax.legend(title="Strahler 分级", fontsize=7.5, title_fontsize=8, loc="lower left",
              framealpha=0.92)
    setup(ax, xlim[:2], xlim[2:], "头屯河上游流域河网水系图",
          f"共 {len(st)} 条河段，总长 {st['length_km'].sum():.0f} km")
    north(ax)
    fig.tight_layout()
    p = os.path.join(FIG, "fig4_河网水系.png")
    fig.savefig(p, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


def fig_subbasin(level="L1"):
    sub = gpd.read_file(os.path.join(VEC, f"subbasin_{level}.gpkg"),
                        layer=f"subbasin_{level}")
    st = gpd.read_file(os.path.join(VEC, f"stream_{level}.gpkg"),
                       layer=f"stream_{level}")
    basin = gpd.read_file(os.path.join(VEC, "basin.gpkg"), layer="basin")
    dem, tr, prof = read(os.path.join(RAS, "filled_dem.tif"))
    basin_r, _, _ = read(os.path.join(RAS, "basin_mask.tif"))
    rows, cols = prof["height"], prof["width"]
    xlim, _, _ = load_view()

    fig, ax = plt.subplots(figsize=(8.6, 9.6))
    ax.imshow(np.where(basin_r > 0.5, dem, np.nan), cmap="Greys", alpha=0.45,
              extent=(tr.c, tr.c + tr.a * cols, tr.f + tr.e * rows, tr.f))
    sub.plot(ax=ax, column="sub_id", cmap="tab20", alpha=0.5, edgecolor="#333333",
             linewidth=0.7)
    st.plot(ax=ax, color="#0b5394", lw=0.9)
    basin.boundary.plot(ax=ax, color="#7a0026", lw=1.5)
    for _, row in sub.iterrows():
        p = row.geometry.representative_point()
        ax.annotate(f"{int(row['sub_id'])}", (p.x, p.y), ha="center", va="center",
                    fontsize=9, fontweight="bold", zorder=25,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#555555",
                              lw=0.5, alpha=0.9))
    setup(ax, xlim[:2], xlim[2:], f"头屯河上游流域子流域划分图（{level} 级）",
          f"共 {len(sub)} 个子流域，合计 {sub['area_km2'].sum():.0f} km²")
    north(ax)
    scalebar(ax, xlim)
    fig.tight_layout()
    p = os.path.join(FIG, f"fig3_子流域_{level}.png")
    fig.savefig(p, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


def fig_stations():
    stations = gpd.read_file(os.path.join(VEC, "stations.gpkg"),
                             layer="stations").to_crs(32645)
    sub = gpd.read_file(os.path.join(VEC, "subbasin_L1.gpkg"), layer="subbasin_L1")
    st = gpd.read_file(os.path.join(VEC, "stream_L1.gpkg"), layer="stream_L1")
    basin = gpd.read_file(os.path.join(VEC, "basin.gpkg"), layer="basin")
    dem, tr, prof = read(os.path.join(RAS, "filled_dem.tif"))
    basin_r, _, _ = read(os.path.join(RAS, "basin_mask.tif"))
    rows, cols = prof["height"], prof["width"]
    xlim, _, _ = load_view()
    rgba = hillshade_rgba(dem, basin_r < 0.5, ve=1.5)

    fig, ax = plt.subplots(figsize=(9.4, 10.2))
    ax.imshow(rgba, extent=(tr.c, tr.c + tr.a * cols, tr.f + tr.e * rows, tr.f))
    sub.boundary.plot(ax=ax, color="#555555", lw=0.7, ls="--")
    st.plot(ax=ax, color="#0b5394", lw=0.9)
    basin.boundary.plot(ax=ax, color="#7a0026", lw=1.6)

    style = {"水文站": dict(marker="*", s=330, c="#d62728", edgecolors="white",
                          linewidths=1.0, zorder=26, label="水文站"),
             "水位站": dict(marker="^", s=140, c="#ff7f0e", edgecolors="white",
                          linewidths=0.8, zorder=26, label="水位站"),
             "雨量站": dict(marker="o", s=70, c="#1f77b4", edgecolors="white",
                          linewidths=0.7, zorder=26, label="雨量站")}
    for kind, kw in style.items():
        g = stations[stations["kind"] == kind]
        if len(g):
            ax.scatter(g.geometry.x, g.geometry.y, **kw)
    for _, r in stations.iterrows():
        ax.annotate(r["code"], (r.geometry.x, r.geometry.y),
                    xytext=(5, 4), textcoords="offset points", fontsize=6.5,
                    color="#111111", zorder=27,
                    bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none",
                              alpha=0.75))
    ax.legend(loc="lower right", fontsize=8, framealpha=0.92, title="站点类型",
              title_fontsize=8)
    setup(ax, xlim[:2], xlim[2:], "头屯河上游流域水文自动测报站网布设图",
          f"水文站 1 处、水位站 3 处、雨量站 {int((stations['kind']=='雨量站').sum())} 处")
    north(ax)
    scalebar(ax, xlim)
    fig.tight_layout()
    p = os.path.join(FIG, "fig6_站网布设.png")
    fig.savefig(p, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


def fig_hypsometric():
    dem, tr, prof = read(os.path.join(RAS, "filled_dem.tif"))
    basin_r, _, _ = read(os.path.join(RAS, "basin_mask.tif"))
    z = dem[basin_r > 0.5]
    z = z[np.isfinite(z)]
    zmin, zmax = float(z.min()), float(z.max())
    hist, edges = np.histogram(z, bins=np.linspace(zmin, zmax, 56))
    mid = (edges[:-1] + edges[1:]) / 2
    cum = np.cumsum(hist) / hist.sum() * 100
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))
    axes[0].barh(mid, hist / hist.sum() * 100, height=(edges[1] - edges[0]) * 0.9,
                 color="#3a7ca5", edgecolor="none")
    axes[0].set_xlabel("面积占比 / %", fontsize=9)
    axes[0].set_ylabel("高程 / m", fontsize=9)
    axes[0].set_title("(a) 高程—面积分布", fontsize=11)
    axes[0].grid(alpha=0.3, ls=":")
    axes[1].plot(cum, mid, color="#c0392b", lw=1.9)
    axes[1].set_xlabel("累计面积 / %", fontsize=9)
    axes[1].set_ylabel("高程 / m", fontsize=9)
    axes[1].set_title("(b) 高程—面积曲线", fontsize=11)
    axes[1].grid(alpha=0.3, ls=":")
    fig.suptitle(f"头屯河上游流域高程统计特征（{zmin:.0f}–{zmax:.0f} m）",
                 fontsize=13, fontweight="bold")
    fig.tight_layout()
    p = os.path.join(FIG, "fig5_高程面积曲线.png")
    fig.savefig(p, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


if __name__ == "__main__":
    for fn in (fig_overview, fig_dem, fig_slope_aspect, fig_stream,
               fig_subbasin, fig_stations, fig_hypsometric):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("FAILED", fn.__name__, type(e).__name__, e)

