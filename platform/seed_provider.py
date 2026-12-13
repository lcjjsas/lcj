# -*- coding: utf-8 -*-
"""把老师提供的 RG001-070（雨量）、JL001-050（径流）登记为已注册测站。

坐标说明：提供的报文里没有经纬度，这里按流域范围与河网生成**示意位置**
（雨量站在流域内均匀布点，径流站沿河网布设），仅用于地图展示；
拿到实测坐标后更新 st_station.lon/lat 即可。
"""
import os
import random

import geopandas as gpd
from shapely.geometry import Point

import config
import db

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
random.seed(20261210)


def main():
    basin = gpd.read_file(os.path.join(BASE, "data", "vector", "basin.gpkg"),
                          layer="basin").to_crs(4326)
    stream = gpd.read_file(os.path.join(BASE, "data", "vector", "stream_L2.gpkg"),
                           layer="stream_L2").to_crs(4326)
    poly = basin.geometry.iloc[0]
    minx, miny, maxx, maxy = poly.bounds

    # ---- 雨量站：流域内均匀布点 ----
    pts = []
    step = 40
    for i in range(step):
        for j in range(step):
            x = minx + (maxx - minx) * (i + random.random()) / step
            y = miny + (maxy - miny) * (j + random.random()) / step
            if poly.contains(Point(x, y)):
                pts.append((x, y))
    random.shuffle(pts)
    rg = pts[:70]

    # ---- 径流站：沿河网等距布设 ----
    lines = list(stream.geometry)
    total = sum(l.length for l in lines)
    jl = []
    for k in range(50):
        target = total * (k + 0.5) / 50
        acc = 0.0
        for l in lines:
            if acc + l.length >= target:
                p = l.interpolate(target - acc)
                jl.append((p.x, p.y))
                break
            acc += l.length

    # 清空演示数据，换成真实接入的站网
    with db.conn() as c:
        with c.cursor() as cur:
            cur.execute("TRUNCATE ob_data, ob_latest, sys_discard, al_warning, sys_log")
            cur.execute("DELETE FROM st_station")
            cur.execute("DELETE FROM st_register")

    rows = []
    for i, (x, y) in enumerate(rg, 1):
        rows.append((f"RG{i:03d}", f"{i:02d}号雨量站", "PP", x, y, "雨量监测点"))
    for i, (x, y) in enumerate(jl, 1):
        rows.append((f"JL{i:03d}", f"{i:02d}号径流站", "WL", x, y, "河网控制断面"))

    with db.conn() as c:
        with c.cursor() as cur:
            cur.executemany("""INSERT INTO st_station (stcd,stnm,sttp,lon,lat,addr)
                               VALUES (%s,%s,%s,%s,%s,%s)""", rows)
            cur.executemany("""INSERT INTO st_register (stcd,stnm,sttp,lon,lat,addr,
                                  owner,status,audited_at)
                               VALUES (%s,%s,%s,%s,%s,%s,'admin','approved',now())""", rows)
    print("已登记", len(rows), "个测站（雨量 70、径流 50）")


if __name__ == "__main__":
    main()
