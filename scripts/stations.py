# -*- coding: utf-8 -*-
"""Hydrological telemetering station layout for the Toutun upstream basin.

Design rules used here (course-design conventions):
  * one control hydrometric station at the basin outlet,
  * three water-level stations along the main stem (25/50/75 % of the stem),
  * rain gauges at roughly one per 80 km2, spread over the elevation range of
    every first-order sub-basin so that high-mountain and valley rainfall are
    both sampled.
"""
import json
import os
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform as warp_transform
from shapely.geometry import Point

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
RAS = os.path.join(BASE, "data", "raster")
VEC = os.path.join(BASE, "data", "vector")
TAB = os.path.join(BASE, "output", "tables")
os.makedirs(TAB, exist_ok=True)

# 子流域面积 / 目标雨量站数（站网密度约 1 站 / 80 km²）
GAUGE_DENSITY_KM2 = 60.0


def main():
    with rasterio.open(os.path.join(RAS, "filled_dem.tif")) as ds:
        dem = ds.read(1).astype("float32")
        tr = ds.transform
    with rasterio.open(os.path.join(RAS, "slope_deg.tif")) as ds:
        slope = ds.read(1).astype("float32")
    with rasterio.open(os.path.join(RAS, "subbasin_L1.tif")) as ds:
        subr = ds.read(1)
    rows, cols = dem.shape
    cell = abs(tr.a) * abs(tr.e) / 1e6

    basin = gpd.read_file(os.path.join(VEC, "basin.gpkg"), layer="basin")
    sub = gpd.read_file(os.path.join(VEC, "subbasin_L1.gpkg"), layer="subbasin_L1")
    st = gpd.read_file(os.path.join(VEC, "stream_L1.gpkg"), layer="stream_L1")
    with open(os.path.join(BASE, "data", "work", "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    x_o, y_o = meta["outlet_xy"]

    def cell_of(x, y):
        return int((y - tr.f) / tr.e), int((x - tr.c) / tr.a)

    def lonlat(x, y):
        lo, la = warp_transform("EPSG:32645", "EPSG:4326", [x], [y])
        return float(lo[0]), float(la[0])

    def xy_of(r, c):
        return tr.c + (c + 0.5) * tr.a, tr.f + (r + 0.5) * tr.e

    recs = []

    # ---- control hydrometric station --------------------------------------
    lo, la = lonlat(x_o, y_o)
    r_o, c_o = cell_of(x_o, y_o)
    recs.append(dict(code="TT01", name="头屯河出山口控制水文站", kind="水文站",
                     lon=round(lo, 5), lat=round(la, 5),
                     elev_m=round(float(dem[r_o, c_o])), sub_id=0,
                     ctrl_area_km2=round(meta["area_km2"], 1),
                     comm="4G/5G + 北斗短报文", note="流域出口控制断面：水位、流量、泥沙、水质"))

    # ---- water-level stations along the main stem -------------------------
    st["cx"] = st.geometry.apply(lambda g: g.coords[-1][0])
    st["cy"] = st.geometry.apply(lambda g: g.coords[-1][1])
    st["d_out"] = np.hypot(st["cx"] - x_o, st["cy"] - y_o)
    cur_id = st.loc[st["d_out"].idxmin(), "link_id"]
    chain = []
    for _ in range(len(st)):
        row = st.loc[st["link_id"] == cur_id]
        if row.empty:
            break
        cur = row.iloc[0]
        chain.append(cur)
        start = cur.geometry.coords[0]
        ups = st[st["link_id"] != cur_id]
        cand = ups[np.hypot(ups["cx"] - start[0], ups["cy"] - start[1]) < 90]
        if cand.empty:
            break
        cur_id = cand.sort_values("uparea_km2", ascending=False).iloc[0]["link_id"]
    chain = chain[::-1]
    lines = [r.geometry for r in chain]
    total = sum(g.length for g in lines)
    pts = []
    for frac in (0.25, 0.50, 0.75):
        target, acc = frac * total, 0.0
        for g in lines:
            if acc + g.length >= target:
                p = g.interpolate(target - acc)
                pts.append((p.x, p.y, frac))
                break
            acc += g.length
    for i, (x, y, frac) in enumerate(pts, start=2):
        lo, la = lonlat(x, y)
        r, c = cell_of(x, y)
        recs.append(dict(code=f"TT0{i}", name=f"头屯河干流水位站{i-1}号", kind="水位站",
                         lon=round(lo, 5), lat=round(la, 5),
                         elev_m=round(float(dem[r, c])), sub_id=0,
                         ctrl_area_km2=round(frac * meta["area_km2"], 0),
                         comm="4G/5G + 北斗短报文",
                         note=f"干流 {frac*100:.0f}% 流程处，监测洪水演进"))

    # ---- rain gauges ------------------------------------------------------
    sub = sub.sort_values("area_km2", ascending=False).reset_index(drop=True)
    sub["n_gauge"] = np.clip(np.round(sub["area_km2"] / GAUGE_DENSITY_KM2), 1, 4).astype(int)
    while sub["n_gauge"].sum() > 24:
        i = sub["n_gauge"].idxmax()
        sub.loc[i, "n_gauge"] -= 1
        if sub["n_gauge"].max() <= 1:
            break

    k = 5
    for _, row in sub.iterrows():
        sid = int(row["sub_id"])
        m = subr == sid
        if not m.any():
            continue
        rr, cc = np.where(m)
        z = dem[rr, cc]
        sl = np.nan_to_num(slope[rr, cc], nan=90)
        n = int(row["n_gauge"])
        targets = np.percentile(z, np.linspace(25, 80, n)) if n > 1 else [np.median(z)]
        for j, tz in enumerate(targets):
            ok = sl < 32
            if ok.sum() < 5:
                ok = np.ones_like(sl, bool)
            d = np.where(ok, np.abs(z - tz), np.inf)
            i = int(np.argmin(d))
            if not np.isfinite(d[i]):
                i = int(np.argmin(np.abs(z - tz)))
            x, y = xy_of(rr[i], cc[i])
            lo, la = lonlat(x, y)
            zz = float(dem[rr[i], cc[i]])
            recs.append(dict(
                code=f"TT{k:02d}",
                name=f"{sid}号子流域雨量站" + ("" if j == 0 else f"-{j+1}"),
                kind="雨量站", lon=round(lo, 5), lat=round(la, 5),
                elev_m=round(zz), sub_id=sid,
                ctrl_area_km2=round(row["area_km2"], 1),
                comm="北斗短报文" if zz > 2600 else "4G/5G + 北斗（备份）",
                note=f"子流域 {row['area_km2']:.0f} km²，平均坡度 "
                     f"{row['slope_mean']:.0f}°，高程带 {zz:.0f} m"))
            k += 1

    df = pd.DataFrame(recs)
    df.to_csv(os.path.join(TAB, "station_network.csv"), index=False, encoding="utf-8-sig")
    gdf = gpd.GeoDataFrame(
        df, geometry=[Point(r["lon"], r["lat"]) for _, r in df.iterrows()], crs="EPSG:4326")
    gdf.to_file(os.path.join(VEC, "stations.gpkg"), layer="stations", driver="GPKG")
    print(df[["code", "name", "kind", "lon", "lat", "elev_m", "ctrl_area_km2"]].to_string(index=False))
    print(f"\ntotal {len(df)} stations: rain {sum(df.kind=='雨量站')}, "
          f"level {sum(df.kind=='水位站')}, hydro {sum(df.kind=='水文站')}")
    with open(os.path.join(BASE, "data", "work", "stations.json"), "w", encoding="utf-8") as f:
        json.dump(recs, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()

