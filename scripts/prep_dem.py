# -*- coding: utf-8 -*-
"""Mosaic the Copernicus 30 m tiles and reproject to UTM 45N (EPSG:32645)."""
import glob
import os
import subprocess
import sys

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
RAW = os.path.join(BASE, "data", "dem", "raw", "cop30")
WORK = os.path.join(BASE, "data", "dem")
GDAL = r"C:\Program Files\QGIS 3.44.15\bin"
os.makedirs(WORK, exist_ok=True)

VRT = os.path.join(WORK, "cop30_mosaic.vrt")
OUT = os.path.join(WORK, "toutun_dem30_utm45.tif")


def run(args):
    print(" ".join(os.path.basename(a) if i == 0 else a for i, a in enumerate(args)),
          flush=True)
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        raise SystemExit(f"failed: {args[0]}")


def main():
    tiles = sorted(glob.glob(os.path.join(RAW, "*.tif")))
    if len(tiles) < 4:
        raise SystemExit(f"only {len(tiles)} tiles present, expected 4")
    if os.path.exists(VRT):
        os.remove(VRT)
    run([os.path.join(GDAL, "gdalbuildvrt.exe"), "-q", VRT] + tiles)
    run([
        os.path.join(GDAL, "gdalwarp.exe"),
        "-q", "-overwrite",
        "-t_srs", "EPSG:32645",
        "-te_srs", "EPSG:4326",
        "-te", "86.50", "43.00", "87.80", "44.90",
        "-tr", "30", "30",
        "-r", "bilinear",
        "-dstnodata", "-32767",
        "-of", "GTiff",
        "-co", "TILED=YES", "-co", "COMPRESS=DEFLATE", "-co", "BIGTIFF=IF_SAFER",
        VRT, OUT,
    ])
    print("wrote", OUT, os.path.getsize(OUT) / 1e6, "MB", flush=True)


if __name__ == "__main__":
    main()
