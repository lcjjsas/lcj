# -*- coding: utf-8 -*-
"""Fetch Tianditu satellite tiles and assemble a georeferenced overview image.

Used only to identify which of the DEM channels is the Toutun River and where
the reservoir / mountain front sits.
"""
import io
import math
import os
import ssl
import urllib.request

from PIL import Image, ImageDraw, ImageFont

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
OUT = os.path.join(BASE, "output", "figures")
os.makedirs(OUT, exist_ok=True)

TK = "f1a5b2c434607d3ebf3552166c3b4dc3"
Z = 12
LON0, LON1 = 86.55, 87.75
LAT0, LAT1 = 43.25, 44.15
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def deg2num(lon, lat, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat)))
         / math.pi) / 2.0 * n
    return x, y


def num2lon(x, z):
    return x / 2 ** z * 360.0 - 180.0


def num2lat(y, z):
    n = math.pi - 2.0 * math.pi * y / 2 ** z
    return math.degrees(math.atan(math.sinh(n)))


def fetch(x, y, z, layer="img_w"):
    url = (f"https://t{(x + y) % 8}.tianditu.gov.cn/DataServer?"
           f"T={layer}&X={x}&Y={y}&L={z}&tk={TK}")
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
                return Image.open(io.BytesIO(r.read())).convert("RGB")
        except Exception:  # noqa: BLE001
            continue
    return None


def main():
    x0, y0 = deg2num(LON0, LAT1, Z)
    x1, y1 = deg2num(LON1, LAT0, Z)
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    w, h = (x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256
    canvas = Image.new("RGB", (w, h), (30, 30, 30))
    n = 0
    for xi in range(x0, x1 + 1):
        for yi in range(y0, y1 + 1):
            t = fetch(xi, yi, Z)
            if t is not None:
                canvas.paste(t, ((xi - x0) * 256, (yi - y0) * 256))
                n += 1
    print(f"tiles {n}/{(x1-x0+1)*(y1-y0+1)}")

    d = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 22)
        small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 16)
    except Exception:  # noqa: BLE001
        font = small = ImageFont.load_default()

    for lon in [round(LON0 * 10) / 10 + i * 0.1 for i in range(14)]:
        if not (LON0 <= lon <= LON1):
            continue
        px = (deg2num(lon, LAT1, Z)[0] - x0) * 256
        d.line([(px, 0), (px, h)], fill=(255, 255, 0), width=1)
        d.text((px + 3, 4), f"{lon:.1f}E", fill=(255, 255, 0), font=small)
    for lat in [round(LAT0 * 10) / 10 + i * 0.1 for i in range(10)]:
        if not (LAT0 <= lat <= LAT1):
            continue
        py = (deg2num(LON0, lat, Z)[1] - y0) * 256
        d.line([(0, py), (w, py)], fill=(255, 255, 0), width=1)
        d.text((4, py + 2), f"{lat:.1f}N", fill=(255, 255, 0), font=small)

    marks = [("A", 86.856, 43.600), ("B", 86.907, 43.700), ("C", 87.104, 43.600),
             ("D", 87.200, 43.700), ("E", 87.473, 43.600), ("F", 87.010, 43.800)]
    for name, lon, lat in marks:
        px = (deg2num(lon, LAT1, Z)[0] - x0) * 256
        py = (deg2num(LON0, lat, Z)[1] - y0) * 256
        d.ellipse([px - 7, py - 7, px + 7, py + 7], outline=(255, 0, 0), width=3)
        d.text((px + 9, py - 10), name, fill=(255, 80, 80), font=font)

    p = os.path.join(OUT, "_tianditu_overview.png")
    canvas.save(p)
    print("saved", p, canvas.size)


if __name__ == "__main__":
    main()
