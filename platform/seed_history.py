# -*- coding: utf-8 -*-
"""生成演示用历史数据（直接入库），并保留最近数据供前端展示。"""
import math
import random
from datetime import datetime, timedelta

import config
import db

random.seed(20261210)
T0 = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(days=7)
N_HOUR = 7 * 24


def rain_pattern(i):
    """7 天里安排 3 场雨。"""
    storms = [(20, 6, 8.0), (75, 4, 12.0), (140, 7, 6.0)]
    v = 0.0
    for start, dur, peak in storms:
        k = i - start
        if 0 <= k < dur:
            x = k / max(dur - 1, 1)
            v += peak * (x ** 1.4) * ((1 - x) ** 1.2) * 3.2
    if random.random() < 0.05:
        v += random.uniform(0.1, 0.6)
    return round(v, 1)


def main():
    st = db.q("SELECT stcd, sttp FROM st_station ORDER BY stcd")
    rows = []
    latest = []
    for hour in range(N_HOUR):
        ts = T0 + timedelta(hours=hour)
        rain = rain_pattern(hour)
        z = 1.0 + 0.9 * (rain / 12.0) + random.gauss(0, 0.01)
        q = 6 + 90 * max(0, z - 1.0) ** 1.6
        for s in st:
            code, tp = s["stcd"], s["sttp"]
            if tp == "PP":
                f = 0.7 + random.uniform(0, 0.8)
                rows.append((code, "P", ts, round(max(0.0, rain * f), 1)))
            elif tp in ("WL", "HY"):
                fac = 1.0 if tp == "HY" else random.uniform(0.55, 0.8)
                zz = round(1.0 + (z - 1.0) * fac + random.gauss(0, 0.008), 3)
                rows.append((code, "Z", ts, zz))
                if tp == "HY":
                    rows.append((code, "Q", ts, round(6 + 90 * max(0, zz - 1) ** 1.6, 2)))
            elif tp == "WQ":
                rows.append((code, "PH", ts, round(8.0 + random.gauss(0, 0.06), 2)))
                rows.append((code, "TB", ts, round(max(3, 9 + rain * 1.5), 1)))
                rows.append((code, "EC", ts, round(390 + random.gauss(0, 12), 1)))
                rows.append((code, "DO", ts, round(max(4.5, 8.4 - rain * 0.05), 2)))
                rows.append((code, "NH3N", ts, round(max(0.05, 0.25 + rain * 0.004), 3)))
            elif tp == "MET":
                rows.append((code, "AT", ts, round(2 + 6 * math.sin(math.pi * (ts.hour - 6) / 12) + random.gauss(0, .3), 1)))
                rows.append((code, "RH", ts, round(min(95, 45 + rain * 4), 0)))
                rows.append((code, "WS", ts, round(abs(random.gauss(2.5, 1.0)), 1)))
                rows.append((code, "E", ts, round(max(0, 0.15 - rain * 0.01), 2)))

    with db.conn() as c:
        with c.cursor() as cur:
            cur.executemany("""INSERT INTO ob_data (stcd,elem,ts,val,qc)
                               VALUES (%s,%s,%s,%s,0)
                               ON CONFLICT (stcd,elem,ts) DO NOTHING""", rows)
            cur.execute("""INSERT INTO ob_latest (stcd,elem,ts,val)
                SELECT DISTINCT ON (stcd,elem) stcd,elem,ts,val
                FROM ob_data ORDER BY stcd,elem,ts DESC
                ON CONFLICT (stcd,elem) DO UPDATE
                  SET ts=EXCLUDED.ts, val=EXCLUDED.val""")
            cur.execute("UPDATE st_station SET online=true, last_seen=now()")
    print("历史数据写入", len(rows), "条")


if __name__ == "__main__":
    main()
