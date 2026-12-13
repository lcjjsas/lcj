# -*- coding: utf-8 -*-
"""初始化主数据并生成 7 天模拟观测数据（含断网补传演示）。"""
import math
import os
import random
from datetime import datetime, timedelta

import config
import db
import simulator as sim

random.seed(20261201)
T0 = datetime(2026, 11, 24, 0, 0)
DAYS = 7
STEP = 5                      # 分钟
OUTAGE = (datetime(2026, 11, 27, 12, 0), datetime(2026, 11, 27, 14, 0))


def init_master():
    stations = config.load_stations()
    for st in stations:
        db.upsert_station(st)
        devs = config.device_model(st)
        for i, (tp, model, acc, elem) in enumerate(devs):
            devcd = f"{st['code']}-D{i+1}"
            db.upsert_device(devcd, st["code"], tp, model, "国产", st["comm"])
            if elem:
                db.upsert_sensor(f"{st['code']}-{elem}", devcd, st["code"], elem,
                                 config.ELEMENTS[elem][1], acc, acc)
        for elem in config.station_elements(st):
            if not any(s["elem"] == elem for s in db.sensors(st["code"])):
                db.upsert_sensor(f"{st['code']}-{elem}", f"{st['code']}-D1", st["code"],
                                 elem, config.ELEMENTS[elem][1])
        for elem, lv in config.DEFAULT_THRESHOLDS.items():
            if elem in config.station_elements(st):
                for name, thr in lv:
                    with db.conn() as c:
                        c.execute("""INSERT OR REPLACE INTO cfg_threshold
                                     (stcd,elem,level,thr) VALUES (?,?,?,?)""",
                                  (st["code"], elem, name, thr))
    return stations


def reg_encode(elem, val):
    """把物理量编码成 16 位寄存器整数（与真机一致的做法）。"""
    if elem == "P":
        return int(round(val * 10)) & 0xFFFF
    if elem in ("Z", "T", "AT", "E", "DO", "NH3N"):
        return int(round((val + 50) * 1000)) & 0xFFFF
    if elem in ("Q", "EC", "TB", "RH"):
        return int(round(val * 100)) & 0xFFFF
    if elem == "PH":
        return int(round(val * 100)) & 0xFFFF
    return int(round(val * 100)) & 0xFFFF


def build_series(stations):
    """按站生成各要素的 7 天序列。"""
    n = DAYS * 24 * 60 // STEP
    rain = sim.rain_series(T0, DAYS * 24, STEP)
    z = sim.level_from_rain(rain)
    data = {}
    for st in stations:
        code = st["code"]
        data[code] = {}
        if st["type"] == "PP":
            # 山区站雨量按高程放大，各站随机扰动
            f = 0.75 + (st["elev"] or 1500) / 4000 * 0.7
            data[code]["P"] = [round(max(0.0, p * f * random.uniform(0.9, 1.1)), 2)
                               for p in rain]
        elif st["type"] in ("WL", "HY"):
            # 支流/上游站水位变幅小、相位略滞后
            lag = int(random.uniform(0, 6))
            fac = 1.0 if st["type"] == "HY" else random.uniform(0.55, 0.75)
            zs = [max(0.3, v * fac) for v in z[lag:] + z[:lag]]
            data[code]["Z"] = [round(v, 3) for v in zs]
            data[code]["T"] = [round(4 + 3 * math.sin(2 * math.pi * (i % 288) / 288) + random.gauss(0, 0.15), 2)
                               for i in range(n)]
            if st["type"] == "HY":
                data[code]["Q"] = [sim.flow_from_level(v) for v in zs]
        elif st["type"] == "WQ":
            q = [sim.flow_from_level(v) for v in z]
            data[code]["PH"] = [round(8.0 + random.gauss(0, 0.08), 2) for _ in range(n)]
            data[code]["TB"] = [round(max(3, 8 + v * 0.9 + random.gauss(0, 2)), 1) for v in q]
            data[code]["EC"] = [round(380 + random.gauss(0, 15), 1) for _ in range(n)]
            data[code]["DO"] = [round(max(4, 8.6 - v * 0.012 + random.gauss(0, 0.25)), 2) for v in q]
            data[code]["NH3N"] = [round(max(0.05, 0.25 + v * 0.002 + random.gauss(0, 0.05)), 3) for v in q]
            data[code]["T"] = [round(6 + 2 * math.sin(2 * math.pi * (i % 288) / 288), 2) for i in range(n)]
    return data, n


def main():
    db.init_db(reset=True)
    stations = init_master()
    print(f"主数据：{len(stations)} 个测站，"
          f"{sum(len(db.devices(s['code'])) for s in stations)} 台设备")

    data, n = build_series(stations)
    ch = sim.ModbusChannel(slave=1)
    pub = sim.MqttPublisher()
    saf = sim.StoreAndForward()
    print("MQTT:", "已连接 Broker" if pub.connected else "无 Broker，报文写入本地 topic 文件")

    rows, buf = 0, []
    retried = 0
    offline_logged = False
    for i in range(n):
        tm = (T0 + timedelta(minutes=i * STEP)).strftime("%Y-%m-%d %H:%M:%S")
        online = not (OUTAGE[0] <= datetime.strptime(tm, "%Y-%m-%d %H:%M:%S") <= OUTAGE[1])
        if not online and not offline_logged:
            db.add_log("offline", "公网中断，转入本地缓存", None)
            offline_logged = True
        if online and offline_logged:
            db.add_log("online", "网络恢复，开始补传", None)
            offline_logged = False

        for st in stations:
            for elem, vals in data[st["code"]].items():
                v = vals[i]
                reg = reg_encode(elem, v)
                # 走一遍真实的 帧编码 → 解析 链路
                got = ch.read_registers(0, 1, [reg])
                if got is None:
                    continue
                vv = (got[0] - 50 * 1000) / 1000.0 if elem in ("Z", "T", "AT", "E") else v
                payload = dict(stcd=st["code"], elem=elem, tm=tm, val=v,
                               raw=reg, src="modbus")
                if online:
                    pub.publish(payload)
                    buf.append((st["code"], elem, tm, v, 0))
                else:
                    saf.push(payload)
        if len(buf) >= 4000:
            db.insert_many_raw(buf, src="modbus")
            rows += len(buf)
            buf = []
    if buf:
        db.insert_many_raw(buf, src="modbus")
        rows += len(buf)

    queued = saf.size()
    if queued:
        def replay(p):
            db.insert_raw(p["stcd"], p["elem"], p["tm"], p["val"], 0, src="retry")
        n_flush = saf.flush(replay)
        retried = n_flush
        db.add_log("retry", f"补传完成，共 {n_flush} 条", None)

    # 小时汇总（雨量求和，其余取均值）
    with db.conn() as c:
        c.execute("""INSERT OR REPLACE INTO ob_data_hour (stcd,elem,tm,val)
            SELECT stcd, elem, strftime('%Y-%m-%d %H:00:00', tm),
                   CASE WHEN elem='P' THEN SUM(val) ELSE AVG(val) END
            FROM ob_data_raw GROUP BY stcd, elem, strftime('%Y-%m-%d %H:00:00', tm)""")
        c.execute("""INSERT OR REPLACE INTO ob_water_quality
            (stcd,tm,ph,tb,ec,do_,nh3n,wt,qc)
            SELECT stcd, strftime('%Y-%m-%d %H:00:00', tm),
                   AVG(CASE WHEN elem='PH' THEN val END),
                   AVG(CASE WHEN elem='TB' THEN val END),
                   AVG(CASE WHEN elem='EC' THEN val END),
                   AVG(CASE WHEN elem='DO' THEN val END),
                   AVG(CASE WHEN elem='NH3N' THEN val END),
                   AVG(CASE WHEN elem='T' THEN val END), 0
            FROM ob_data_raw GROUP BY stcd, strftime('%Y-%m-%d %H:00:00', tm)""")

    gen_warnings()
    pub.close()

    s = db.stats()
    print(f"观测数据 {s['raw']} 条；断网缓存 {queued} 条，补传 {retried} 条；"
          f"告警 {s['warnings']} 条")


def gen_warnings():
    """按 1 h 雨量与水位/流量阈值生成四色告警。"""
    thr = {}
    with db.conn() as c:
        for r in c.execute("SELECT stcd,elem,level,thr FROM cfg_threshold"):
            thr.setdefault((r["stcd"], r["elem"]), []).append((r["level"], r["thr"]))
    order = {"蓝色": 1, "黄色": 2, "橙色": 3, "红色": 4}

    with db.conn() as c:
        peaks = c.execute("""
            SELECT stcd, tm, val FROM ob_data_hour
            WHERE elem='P' AND val > 8 ORDER BY tm""").fetchall()
    for r in peaks:
        levels = thr.get((r["stcd"], "P"), [])
        hit = [(lv, t) for lv, t in levels if r["val"] >= t]
        if not hit:
            continue
        lv, t = max(hit, key=lambda x: order[x[0]])
        db.add_warning(r["stcd"], "P", lv, t, round(r["val"], 1), r["tm"],
                       "1 小时面雨量超阈值")

    with db.conn() as c:
        rows = c.execute("""
            SELECT stcd, elem, tm, val FROM ob_data_hour
            WHERE elem IN ('Z','Q') ORDER BY tm""").fetchall()
    for r in rows:
        levels = thr.get((r["stcd"], r["elem"]), [])
        hit = [(lv, t) for lv, t in levels if r["val"] >= t]
        if not hit:
            continue
        lv, t = max(hit, key=lambda x: order[x[0]])
        db.add_warning(r["stcd"], r["elem"], lv, t, round(r["val"], 2), r["tm"],
                       "超阈值告警")


if __name__ == "__main__":
    main()


