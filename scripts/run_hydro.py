# -*- coding: utf-8 -*-
"""Full D8 hydrology chain for the Toutun River upstream basin.

Steps
  1. priority-flood fill, D8 flow direction, flow accumulation
  2. outlet picked on the main stem where the control area matches the target
  3. basin mask, stream network at two density levels, Strahler order
  4. sub-basins, vector products (GeoPackage) and statistics (CSV)

Usage: run_hydro.py [target_area_km2]
"""
import json
import os
import sys

import numpy as np
from numba import njit
import rasterio
from rasterio.features import shapes as rshapes
from rasterio.warp import transform as warp_transform
from shapely.geometry import LineString, Point, shape
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro_core as hc  # noqa: E402

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
WORK = os.path.join(BASE, "data", "work")
RAS = os.path.join(BASE, "data", "raster")
VEC = os.path.join(BASE, "data", "vector")
TAB = os.path.join(BASE, "output", "tables")
for d in (WORK, RAS, VEC, TAB):
    os.makedirs(d, exist_ok=True)

DEM_PATH = os.environ.get(
    "TOUTUN_DEM", os.path.join(BASE, "data", "dem", "toutun_dem30_utm45.tif"))
NODATA = -32767.0
TARGET_AREA_KM2 = float(sys.argv[1]) if len(sys.argv) > 1 else 1433.0


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- slope
@njit(cache=True)
def horn_slope(dem, nodata, cellsize):
    rows, cols = dem.shape
    slope = np.full((rows, cols), np.nan)
    aspect = np.full((rows, cols), np.nan)
    for r in range(1, rows - 1):
        for c in range(1, cols - 1):
            if nodata[r, c]:
                continue
            z1 = dem[r - 1, c - 1]; z2 = dem[r - 1, c]; z3 = dem[r - 1, c + 1]
            z4 = dem[r, c - 1]; z6 = dem[r, c + 1]
            z7 = dem[r + 1, c - 1]; z8 = dem[r + 1, c]; z9 = dem[r + 1, c + 1]
            dzdx = ((z3 + 2 * z6 + z9) - (z1 + 2 * z4 + z7)) / (8 * cellsize)
            dzdy = ((z7 + 2 * z8 + z9) - (z1 + 2 * z2 + z3)) / (8 * cellsize)
            s = np.sqrt(dzdx * dzdx + dzdy * dzdy)
            slope[r, c] = np.degrees(np.arctan(s))
            asp = np.degrees(np.arctan2(dzdy, -dzdx))
            if asp < 0:
                asp += 360.0
            aspect[r, c] = asp
    return slope, aspect


@njit(cache=True)
def link_downstream(fdir, link, cols, rows):
    """Downstream link id for every link id (-1 when the link ends the network)."""
    nlink = link.max() + 1
    down = np.full(nlink, -1, np.int32)
    for i in range(fdir.size):
        lid = link[i]
        if lid < 0:
            continue
        f = fdir[i]
        if f < 0:
            continue
        r = i // cols
        c = i - r * cols
        j = (r + hc.DR[f]) * cols + (c + hc.DC[f])
        lj = link[j]
        if lj != lid and lj >= 0 and down[lid] < 0:
            down[lid] = lj
    return down


@njit(cache=True)
def strahler_order(link, acc, down, nlink):
    """Incremental Strahler, processed upstream (small accumulation) first."""
    maxacc = np.zeros(nlink, np.float64)
    for i in range(link.size):
        lid = link[i]
        if lid >= 0 and acc[i] > maxacc[lid]:
            maxacc[lid] = acc[i]
    order = np.argsort(maxacc).astype(np.int64)
    sto = np.ones(nlink, np.int32)
    best = np.zeros(nlink, np.int32)
    cnt = np.zeros(nlink, np.int32)
    for k in range(nlink):
        lid = order[k]
        d = down[lid]
        if d >= 0:
            o = sto[lid]
            if o > best[d]:
                best[d] = o
                cnt[d] = 1
            elif o == best[d]:
                cnt[d] += 1
            sto[d] = best[d] + (1 if cnt[d] >= 2 else 0)
    return sto, maxacc


def load_dem():
    with rasterio.open(DEM_PATH) as ds:
        dem = ds.read(1).astype(np.float64)
        prof = ds.profile
        transform = ds.transform
    nodata = (dem == NODATA) | (~np.isfinite(dem)) | (dem < -1000)
    dem[nodata] = 0.0
    return dem, nodata, prof, transform


def probe_channels(acc, transform, rows, cols, cellarea):
    """List the main channels (local maxima of upstream area) along latitudes."""
    grid = acc.reshape(rows, cols)
    log("channel probes: longitude and upstream area of channel cells")
    for lat in np.arange(43.15, 44.31, 0.05):
        y = warp_transform("EPSG:4326", "EPSG:32645", [87.0], [float(lat)])[1][0]
        r = int((y - transform.f) / transform.e)
        if r < 2 or r >= rows - 2:
            continue
        row = grid[r]
        lons = np.array(warp_transform(
            "EPSG:32645", "EPSG:4326",
            list(transform.c + (np.arange(cols) + 0.5) * transform.a),
            [y] * cols)[0])
        cand = [(float(lons[c]), float(row[c] * cellarea)) for c in range(2, cols - 2)
                if row[c] * cellarea > 60 and row[c] >= row[c - 1] and row[c] >= row[c + 1]
                and 86.55 < lons[c] < 87.75]
        cand.sort(key=lambda t: -t[1])
        txt = "  ".join(f"{lo:.3f}E/{a:.0f}" for lo, a in cand[:6])
        log(f"  {lat:.2f}N: {txt}")


def main():
    dem, nodata, prof, transform = load_dem()
    rows, cols = dem.shape
    cellsize = abs(transform.a)
    cellarea = cellsize * cellsize / 1e6
    log(f"DEM {rows}x{cols} ({rows*cols/1e6:.1f} M cells), {cellsize:.0f} m")

    cache = os.path.join(WORK, "grid")
    fp = cache + "_filled.npy"
    if os.path.exists(fp) and np.load(fp, mmap_mode="r").shape == (rows, cols):
        log("0/6 reusing cached fill / flow direction / accumulation")
        filled = np.load(cache + "_filled.npy")
        fdir = np.load(cache + "_fdir.npy").reshape(-1)
        acc = np.load(cache + "_acc.npy").reshape(-1)
    else:
        filled = hc.priority_flood(dem, nodata, 1e-3)
        log("1/6 depressions filled")
        fdir = hc.flow_direction(filled, cellsize)
        order = np.argsort(-filled.ravel(), kind="stable").astype(np.int64)
        acc = hc.flow_accumulate(fdir, order, cols)
        np.save(cache + "_filled.npy", filled.astype("float32"))
        np.save(cache + "_fdir.npy", fdir.reshape(rows, cols))
        np.save(cache + "_acc.npy", acc.astype("float32").reshape(rows, cols))
        log(f"2/6 D8 + accumulation done (max {acc.max()*cellarea:.0f} km2)")

    if os.environ.get("STAGE", "") == "grid":
        probe_channels(acc, transform, rows, cols, cellarea)
        return

    # ---- outlet on the main stem, calibrated against the control area -------
    override = os.environ.get("OUTLET_LONLAT", "").strip()
    if override:
        lon_v, lat_v = [float(x) for x in override.split(",")]
        xs, ys = warp_transform("EPSG:4326", "EPSG:32645", [lon_v], [lat_v])
        c_o = int((xs[0] - transform.c) / transform.a)
        r_o = int((ys[0] - transform.f) / transform.e)
        # snap to the channel: highest accumulation within 20 cells
        rr0, rr1 = max(0, r_o - 20), min(rows, r_o + 21)
        cc0, cc1 = max(0, c_o - 20), min(cols, c_o + 21)
        win = acc.reshape(rows, cols)[rr0:rr1, cc0:cc1]
        j = int(np.argmax(win))
        r_o = rr0 + j // win.shape[1]
        c_o = cc0 + j % win.shape[1]
        outlet = r_o * cols + c_o
        areas = acc[outlet] * cellarea
        # walk downstream until the control area reaches the target value
        guard = 0
        while areas < TARGET_AREA_KM2 and guard < 200000:
            f = fdir[outlet]
            if f < 0:
                break
            rr = outlet // cols
            cc = outlet - rr * cols
            outlet = (rr + hc.DR[f]) * cols + (cc + hc.DC[f])
            areas = acc[outlet] * cellarea
            guard += 1
        r_o, c_o = divmod(outlet, cols)
        log(f"3/6 outlet seeded at ({lon_v:.4f},{lat_v:.4f}), moved downstream "
            f"to ({r_o},{c_o}), control area={areas:.1f} km2")
    else:
        start = int(np.argmax(acc))
        stem = [start]
        cur = start
        while True:
            r, c = divmod(cur, cols)
            best, bestacc = -1, -1.0
            for kk in range(8):
                rr, cc = r + hc.DR[kk], c + hc.DC[kk]
                if 0 <= rr < rows and 0 <= cc < cols:
                    j = rr * cols + cc
                    f = fdir[j]
                    if f >= 0 and (rr + hc.DR[f]) == r and (cc + hc.DC[f]) == c:
                        if acc[j] > bestacc:
                            bestacc, best = acc[j], j
            if best < 0:
                break
            cur = best
            stem.append(cur)
        stem = stem[::-1]
        areas = np.array([acc[i] * cellarea for i in stem])
        k = int(np.argmin(np.abs(areas - TARGET_AREA_KM2)))
        outlet = int(stem[k])
        r_o, c_o = divmod(outlet, cols)
        x_o = transform.c + (c_o + 0.5) * transform.a
        y_o = transform.f + (r_o + 0.5) * transform.e
        lon_o, lat_o = warp_transform("EPSG:32645", "EPSG:4326", [x_o], [y_o])
        log(f"3/6 outlet ({r_o},{c_o}) lon={lon_o[0]:.4f} lat={lat_o[0]:.4f} "
            f"control area={areas[k]:.1f} km2")
        for i in range(max(0, k - 60), min(len(stem), k + 61), 15):
            rr, cc = divmod(int(stem[i]), cols)
            xx = transform.c + (cc + 0.5) * transform.a
            yy = transform.f + (rr + 0.5) * transform.e
            lo_i, la_i = warp_transform("EPSG:32645", "EPSG:4326", [xx], [yy])
            log(f"      cand {areas[i]:7.1f} km2  N{la_i[0]:.4f} E{lo_i[0]:.4f}")

    r_o, c_o = divmod(outlet, cols)
    x_o = transform.c + (c_o + 0.5) * transform.a
    y_o = transform.f + (r_o + 0.5) * transform.e
    lon_o, lat_o = warp_transform("EPSG:32645", "EPSG:4326", [x_o], [y_o])

    basin = hc.upstream_mask(fdir, outlet, cols, rows)
    basin_cells = int(basin.sum())
    log(f"      basin = {basin_cells*cellarea:.1f} km2, {basin_cells} cells")

    slope, aspect = horn_slope(dem, nodata, cellsize)
    log("4/6 slope / aspect")

    # ---- stream network and sub-basins at two levels -----------------------
    levels = {}
    for name, frac in (("L1", 0.05), ("L2", 0.012)):
        thr = max(2.0, basin_cells * frac)
        stream = basin & (acc >= thr)
        sidx = np.argsort(acc).astype(np.int64)
        link, nlink = hc.assign_links(fdir, sidx, stream, cols, rows)
        down = link_downstream(fdir, link, cols, rows)
        sto, linkacc = strahler_order(link, acc, down, nlink)
        sub = hc.cells_to_link(fdir, stream, link, basin, cols, rows)
        levels[name] = dict(stream=stream, link=link, nlink=nlink, down=down,
                            sto=sto, linkacc=linkacc, sub=sub, thr=thr, fdir=fdir)
        log(f"5/6 {name}: threshold {thr*cellarea:.1f} km2, {nlink} links, "
            f"{int(stream.sum())} stream cells")

    write_rasters(filled, fdir, acc, basin, slope, aspect, levels, prof, transform)
    stats = write_vectors(levels, transform, prof, dem, slope, cellsize, cellarea, basin)
    save_meta(dict(outlet_cell=[r_o, c_o], outlet_xy=[x_o, y_o],
                   outlet_lonlat=[lon_o[0], lat_o[0]],
                   area_km2=basin_cells * cellarea, cellsize=cellsize,
                   shape=[rows, cols], levels=stats))
    log("done")


def write_rasters(filled, fdir, acc, basin, slope, aspect, levels, prof, transform):
    def dump(path, arr, dtype, nodata_val):
        p = dict(prof)
        p.update(driver="GTiff", dtype=dtype, count=1, nodata=nodata_val,
                 tiled=True, compress="deflate", BIGTIFF="IF_SAFER")
        with rasterio.open(path, "w", **p) as d:
            d.write(arr.astype(dtype), 1)
    dump(os.path.join(RAS, "filled_dem.tif"), filled, "float32", NODATA)
    dump(os.path.join(RAS, "flowdir.tif"), fdir.reshape(filled.shape), "int8", -1)
    dump(os.path.join(RAS, "flowacc.tif"), acc.reshape(filled.shape), "float32", -1)
    dump(os.path.join(RAS, "basin_mask.tif"), basin.reshape(filled.shape), "uint8", 0)
    dump(os.path.join(RAS, "slope_deg.tif"), slope, "float32", -9999)
    dump(os.path.join(RAS, "aspect_deg.tif"), aspect, "float32", -9999)
    for name, d in levels.items():
        dump(os.path.join(RAS, f"stream_{name}.tif"),
             d["stream"].reshape(filled.shape), "uint8", 0)
        dump(os.path.join(RAS, f"subbasin_{name}.tif"),
             np.where(d["sub"] >= 0, d["sub"], -1).reshape(filled.shape), "int32", -1)
    log("      rasters written")


def _polygonise(arr, transform, keep_positive=True):
    out = {}
    for geom, val in rshapes(arr.astype("int32"), transform=transform):
        v = int(val)
        if v < 0:
            continue
        out.setdefault(v, []).append(shape(geom))
    return {k: unary_union(v) for k, v in out.items()}


def write_vectors(levels, transform, prof, dem, slope, cellsize, cellarea, basin):
    import geopandas as gpd

    rows, cols = prof["height"], prof["width"]
    xs = transform.c + (np.arange(cols) + 0.5) * transform.a
    ys = transform.f + (np.arange(rows) + 0.5) * transform.e

    # work inside the basin bounding box only: 24.9 M cells -> ~2 M
    mask2d = basin.reshape(rows, cols)
    rr, cc = np.where(mask2d)
    r0, r1 = int(rr.min()), int(rr.max()) + 1
    c0, c1 = int(cc.min()), int(cc.max()) + 1
    from affine import Affine
    tr2 = transform * Affine.translation(c0, r0)
    log(f" basin bbox rows {r0}:{r1} cols {c0}:{c1} "
        f"({(r1-r0)*(c1-c0)/1e6:.1f} M cells)")

    basin_arr = np.where(mask2d[r0:r1, c0:c1], 1, -1).astype("int32")
    poly = unary_union(list(_polygonise(basin_arr, tr2).values()))
    poly = poly.simplify(40, preserve_topology=True)
    dem_win = dem.reshape(rows, cols)[r0:r1, c0:c1]
    slope_win = slope[r0:r1, c0:c1]
    m_win = mask2d[r0:r1, c0:c1]
    stat = {
        "area_km2": poly.area / 1e6,
        "perimeter_km": poly.length / 1000,
        "elev_mean": float(np.nanmean(dem_win[m_win])),
        "elev_min": float(np.nanmin(dem_win[m_win])),
        "elev_max": float(np.nanmax(dem_win[m_win])),
        "slope_mean_deg": float(np.nanmean(slope_win[m_win])),
    }
    gpd.GeoDataFrame([{"name": "头屯河上游流域", **stat}], geometry=[poly],
                     crs="EPSG:32645").to_file(
        os.path.join(VEC, "basin.gpkg"), layer="basin", driver="GPKG")
    log(f" basin polygon: {stat['area_km2']:.1f} km2, elev {stat['elev_min']:.0f}-"
        f"{stat['elev_max']:.0f} m, mean slope {stat['slope_mean_deg']:.1f} deg")

    summary = {}
    for name, d in levels.items():
        sub_w = d["sub"].reshape(rows, cols)[r0:r1, c0:c1]
        polys = _polygonise(np.where(sub_w >= 0, sub_w, -1), tr2)

        recs = []
        for lid, geom in polys.items():
            m = sub_w == lid
            if not m.any():
                continue
            recs.append({
                "sub_id": lid + 1,
                "area_km2": geom.area / 1e6,
                "elev_mean": float(np.nanmean(dem_win[m])),
                "elev_min": float(np.nanmin(dem_win[m])),
                "elev_max": float(np.nanmax(dem_win[m])),
                "slope_mean": float(np.nanmean(slope_win[m])),
                "strahler": int(d["sto"][lid]) if lid < d["nlink"] else 0,
                "outlet_area_km2": float(d["linkacc"][lid] * cellarea)
                if lid < d["nlink"] else 0.0,
                "geometry": geom.simplify(25, preserve_topology=True),
            })
        gs = gpd.GeoDataFrame(recs, crs="EPSG:32645").sort_values(
            "area_km2", ascending=False).reset_index(drop=True)
        gs["sub_id"] = np.arange(1, len(gs) + 1)
        gs.to_file(os.path.join(VEC, f"subbasin_{name}.gpkg"),
                   layer=f"subbasin_{name}", driver="GPKG")

        # stream polylines: one line per link, drawn from its head downstream
        paths, offs = hc.link_paths(d["fdir"], d["link"], d["nlink"], cols, rows)
        lines = []
        for lid in range(d["nlink"]):
            idx = paths[offs[lid]:offs[lid + 1]]
            if idx.size < 2:
                continue
            rr = idx // cols
            cc = idx - rr * cols
            coords = list(zip(xs[cc], ys[rr]))
            lines.append({
                "link_id": lid + 1,
                "strahler": int(d["sto"][lid]),
                "length_km": float(LineString(coords).length / 1000),
                "uparea_km2": float(d["linkacc"][lid] * cellarea),
                "geometry": LineString(coords),
            })
        gl = gpd.GeoDataFrame(lines, crs="EPSG:32645")
        gl.to_file(os.path.join(VEC, f"stream_{name}.gpkg"), layer=f"stream_{name}",
                   driver="GPKG")

        summary[name] = {
            "n_subbasins": int(len(gs)),
            "total_area_km2": float(gs["area_km2"].sum()),
            "stream_length_km": float(gl["length_km"].sum()),
            "stats": gs.drop(columns="geometry").to_dict("records"),
        }
        gs.drop(columns="geometry").to_csv(
            os.path.join(TAB, f"subbasin_{name}.csv"), index=False, encoding="utf-8-sig")
        log(f" {name}: {len(gs)} sub-basins, {len(gl)} stream links, "
            f"{gl['length_km'].sum():.0f} km")
    return summary


def save_meta(meta):
    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if hasattr(o, "item"):
            return o.item()
        return o

    with open(os.path.join(WORK, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(clean(meta), f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
