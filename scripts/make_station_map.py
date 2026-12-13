# -*- coding: utf-8 -*-
"""绘制 27 处遥测站点布置图（影像底图 + 按站类区分符号）。"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import geopandas as gpd
from shapely.geometry import Point

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
sys.path.insert(0, os.path.join(BASE, "system"))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import config                      # noqa: E402
import make_maps_style as m        # noqa: E402

FIG = os.path.join(BASE, "output", "figures")


def main():
    stations = config.load_stations()
    basin = gpd.read_file(os.path.join(BASE, "data", "vector", "basin.gpkg"),
                          layer="basin")
    streams = gpd.read_file(os.path.join(BASE, "data", "vector", "stream_L2.gpkg"),
                            layer="stream_L2")
    gdf = gpd.GeoDataFrame(
        stations,
        geometry=[Point(s["lon"], s["lat"]) for s in stations],
        crs="EPSG:4326").to_crs(32645)

    def cls(s):
        if "支流" in s["name"]:
            return "支流控制站"
        return {"HY": "水文站", "WL": "水位站", "PP": "雨量站",
                "WQ": "水质站", "MET": "气象站"}[s["type"]]

    gdf["cls"] = gdf.apply(cls, axis=1)
    style = {
        "水文站":   dict(marker="*", s=520, c="#d62728", label="水文站"),
        "水位站":   dict(marker="^", s=190, c="#ff7f0e", label="水位站"),
        "支流控制站": dict(marker="v", s=180, c="#8c564b", label="支流控制站"),
        "雨量站":   dict(marker="o", s=95, c="#1f77b4", label="雨量站"),
        "水质站":   dict(marker="D", s=150, c="#2ca02c", label="水质站"),
        "气象站":   dict(marker="P", s=170, c="#9467bd", label="气象站"),
    }

    minx, miny, maxx, maxy = basin.total_bounds
    pad = 900
    xlim = (minx - pad, maxx + pad)
    ylim = (miny - pad, maxy + pad)

    fig, ax = plt.subplots(figsize=(9.2, 10.4))
    m.draw_sat(ax, xlim, ylim)
    streams.plot(ax=ax, color="#1e6bd6", lw=0.7, zorder=4, alpha=0.95)
    basin.plot(ax=ax, facecolor=(1, 1, 1, 0.08), edgecolor="#111111",
               linewidth=1.6, zorder=5)

    for name, kw in style.items():
        g = gdf[gdf["cls"] == name]
        if len(g):
            ax.scatter(g.geometry.x, g.geometry.y, edgecolors="white",
                       linewidths=0.9, zorder=20, **kw)

    offs = {"TT01": (10, 12), "TT22": (-36, 12), "TT23": (10, -14),
            "TT26": (-34, -12), "TT20": (8, 6), "TT21": (-26, 6)}
    for _, r in gdf.iterrows():
        dx, dy = offs.get(r["code"], (6, 5))
        ax.annotate(r["code"], (r.geometry.x, r.geometry.y), xytext=(dx, dy),
                    textcoords="offset points", fontsize=6.4, zorder=21,
                    path_effects=[pe.withStroke(linewidth=2.0, foreground="white")])

    handles = []
    for name in style:
        g = gdf[gdf["cls"] == name]
        if len(g):
            h = plt.Line2D([], [], linestyle="", marker=style[name]["marker"],
                           markerfacecolor=style[name]["c"], markeredgecolor="white",
                           markersize=9 if name != "水文站" else 14,
                           label=f"{name}（{len(g)}）")
            handles.append(h)
    handles.append(plt.Line2D([], [], color="#1e6bd6", lw=1.2, label="河网"))
    ax.legend(handles=handles, loc="lower right", fontsize=8, framealpha=0.92,
              title="站类（处）", title_fontsize=8)

    m.setup(ax, xlim, ylim, "头屯河上游流域遥测站点布置图",
            f"共 {len(gdf)} 处　底图：天地图影像　投影：WGS84 / UTM 45N")
    m.north(ax)
    m.scalebar(ax, xlim, km=10)
    fig.tight_layout()
    p = os.path.join(FIG, "fig9_遥测站点布置.png")
    fig.savefig(p, dpi=230, bbox_inches="tight")
    plt.close(fig)
    print("saved", p, len(gdf))


if __name__ == "__main__":
    main()

