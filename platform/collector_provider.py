# -*- coding: utf-8 -*-
"""接入老师提供的 MQTT 数据源（Rain/# 与 Runoff/#，两个只读账号）。

原始报文 → 统一为内部格式：
    雨量：{"stcd","elem":"P","ts","val"}   val = 本轮雨量 mm
    径流：{"stcd","elem":"Z"/"Q","ts","val"}
额外字段（雨强、流速、断面）随 raw 一起入库，便于扩展。
"""
import json
import os
import threading
import time
from datetime import datetime

import paho.mqtt.client as mqtt

import config
import db

SRC = {
    "rain": dict(host="73pd35526.goho.co", port=12056, topic="Rain/#",
                 user=os.environ.get("RAIN_MQTT_USER","rain_readonly"),
                 pwd=os.environ.get("RAIN_MQTT_PWD",""))),
    "runoff": dict(host="73pd35526.goho.co", port=12056, topic="Runoff/#",
                   user=os.environ.get("RUNOFF_MQTT_USER","runoff_readonly"),
                   pwd=os.environ.get("RUNOFF_MQTT_PWD",""))),
}

CNT = {"rain": 0, "runoff": 0, "drop": 0}


def parse_time(s):
    if not s:
        return datetime.now()
    s = s.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S.%f %z", "%Y-%m-%d %H:%M:%S %z",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return datetime.now()


def save(stcd, elem, ts, val, payload, tag):
    if not db.is_registered(stcd):
        db.discard(stcd, f"{tag}/{stcd}", payload, "测站未注册")
        CNT["drop"] += 1
        return
    try:
        with db.conn() as c:
            with c.cursor() as cur:
                cur.execute("""INSERT INTO ob_data (stcd,elem,ts,val,qc,raw)
                               VALUES (%s,%s,%s,%s,0,%s)
                               ON CONFLICT (stcd,elem,ts) DO NOTHING""",
                            (stcd, elem, ts, float(val),
                             __import__("psycopg2").extras.Json(payload)))
        db.upsert_latest(stcd, elem, ts, float(val))
        db.touch_station(stcd)
        CNT[tag] += 1
    except Exception as e:  # noqa: BLE001
        db.log("error", f"入库失败 {e}", stcd)


def on_rain(cli, u, msg):
    try:
        p = json.loads(msg.payload.decode("utf-8"))
    except Exception:
        return
    stcd = p.get("stationId")
    ts = parse_time(p.get("time"))
    if stcd and p.get("rainfallMm") is not None:
        save(stcd, "P", ts, p["rainfallMm"], p, "rain")


def on_runoff(cli, u, msg):
    try:
        p = json.loads(msg.payload.decode("utf-8"))
    except Exception:
        return
    stcd = p.get("stationId")
    ts = parse_time(p.get("time"))
    if not stcd:
        return
    if p.get("waterLevelM") is not None:
        save(stcd, "Z", ts, p["waterLevelM"], p, "runoff")
    if p.get("dischargeM3s") is not None:
        save(stcd, "Q", ts, p["dischargeM3s"], p, "runoff")


def run(name, cb):
    cfg = SRC[name]
    while True:
        try:
            cli = mqtt.Client(client_id=f"hydro_{name}")
            cli.username_pw_set(cfg["user"], cfg["pwd"])
            cli.on_connect = lambda c, u, f, rc: (
                print(f"[{name}] connected rc={rc}", flush=True),
                c.subscribe(cfg["topic"], qos=1))
            cli.on_message = cb
            cli.connect(cfg["host"], cfg["port"], keepalive=60)
            cli.loop_forever()
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] 断开 {e}，10 s 后重连", flush=True)
            time.sleep(10)


def report():
    while True:
        time.sleep(60)
        print(f"[统计] 雨量 {CNT['rain']} 条，径流 {CNT['runoff']} 条，"
              f"丢弃 {CNT['drop']} 条", flush=True)


if __name__ == "__main__":
    threading.Thread(target=run, args=("rain", on_rain), daemon=True).start()
    threading.Thread(target=run, args=("runoff", on_runoff), daemon=True).start()
    threading.Thread(target=report, daemon=True).start()
    print("采集服务已启动，等待数据……", flush=True)
    while True:
        time.sleep(3600)
