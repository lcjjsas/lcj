# -*- coding: utf-8 -*-
"""Parallel chunked downloader for Copernicus DEM 30 m (AWS Open Data).

Direct international connections are throttled to ~16 KB/s here, but the
bandwidth scales with parallel range requests. Each 1 deg x 1 deg COG is
~41 MB; 32 threads x 1 MB chunks gives a usable aggregate rate.
"""
import os
import ssl
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
OUT = os.path.join(BASE, "data", "dem", "raw", "cop30")
os.makedirs(OUT, exist_ok=True)

TILES = [(43, 86), (43, 87), (44, 86), (44, 87)]
CHUNK = 1 << 20
THREADS = 32
RETRIES = 6

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def url_for(lat, lon):
    stem = f"Copernicus_DSM_COG_10_N{lat:02d}_00_E{lon:03d}_00_DEM"
    return (f"https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com/"
            f"{stem}/{stem}.tif")


def head(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
        return int(r.headers["Content-Length"])


def get_range(url, start, end):
    for attempt in range(RETRIES):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": UA, "Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=120, context=ctx) as r:
                data = r.read()
            if not data:
                raise RuntimeError("empty body")
            return data
        except Exception as e:  # noqa: BLE001
            if attempt == RETRIES - 1:
                raise
            time.sleep(1.5 * (attempt + 1))
    return b""


def fetch_tile(lat, lon):
    url = url_for(lat, lon)
    name = os.path.basename(url)
    dst = os.path.join(OUT, name)
    size = head(url)
    if os.path.exists(dst) and os.path.getsize(dst) == size:
        print(f"[skip] {name} already complete", flush=True)
        return True

    print(f"[start] {name} {size/1e6:.1f} MB", flush=True)
    chunks = [(s, min(s + CHUNK, size) - 1) for s in range(0, size, CHUNK)]
    fh = open(dst, "wb")
    fh.truncate(size)
    lock = threading.Lock()
    done = [0]
    t0 = time.time()

    def work(rng):
        data = get_range(url, rng[0], rng[1])
        with lock:
            fh.seek(rng[0])
            fh.write(data)
            done[0] += len(data)
        return len(data)

    with ThreadPoolExecutor(max_workers=THREADS) as ex:
        list(ex.map(work, chunks))
    fh.close()
    dt = time.time() - t0
    got = os.path.getsize(dst)
    print(f"[done] {name} {got/1e6:.1f} MB in {dt:.0f}s "
          f"({got/dt/1024:.0f} KB/s)", flush=True)
    return got == size


if __name__ == "__main__":
    ok = 0
    for lat, lon in TILES:
        try:
            ok += bool(fetch_tile(lat, lon))
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] N{lat}E{lon}: {type(e).__name__} {e}", flush=True)
    print(f"ALL DONE {ok}/{len(TILES)}", flush=True)
