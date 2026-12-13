# -*- coding: utf-8 -*-
"""MQTT 采集服务：订阅报文 → 校验测站是否注册 → 入库 / 丢弃。

报文统一格式（JSON）：
    {"stcd":"TT01","elem":"Z","ts":"2026-12-10 16:30:00","val":1.23,"qc":0}
也兼容主题带站码要素的写法：hydro/{stcd}/{elem}，此时报文可只给 ts/val。
"""
import json
import sys
import time
from datetime import datetime

import paho.mqtt.client as mqtt

import config
import db

LEVEL_ORDER = {"蓝色": 1, "黄色": 2, "橙色": 3, "红色": 4}


def parse_ts(s):
    if not s:
        return datetime.now()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return datetime.now()


def check_warning(stcd, elem, ts, val):
    lv = config.THRESHOLDS.get(elem)
    if not lv or val is None:
        return
    hit = [(n, t) for n, t in lv if val >= t]
    if not hit:
        return
    name, thr = max(hit, key=lambda x: LEVEL_ORDER[x[0]])
    with db.conn() as c:
        with c.cursor() as cur:
            cur.execute("""INSERT INTO al_warning (stcd,elem,level,thr,val,ts)
                           VALUES (%s,%s,%s,%s,%s,%s)""",
                        (stcd, elem, name, thr, val, ts))


def on_connect(client, userdata, flags, rc):
    print(f"[MQTT] connected rc={rc}, subscribe {config.MQTT['topic']}", flush=True)
    client.subscribe(config.MQTT["topic"], qos=1)


def on_message(client, userdata, msg):
    topic = msg.topic
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
    except Exception:
        db.discard(None, topic, {"raw": msg.payload.decode("utf-8", "ignore")},
                   "报文不是合法 JSON")
        return

    parts = topic.split("/")
    stcd = payload.get("stcd") or (parts[1] if len(parts) > 2 else None)
    elem = payload.get("elem") or (parts[2] if len(parts) > 2 else None)
    val = payload.get("val")
    qc = int(payload.get("qc", 0))
    ts = parse_ts(payload.get("ts"))

    if not stcd or not elem or val is None:
        db.discard(stcd, topic, payload, "缺少站码/要素/数值")
        return

    # 核心规则：未注册（未审核通过）的测站，数据一律丢弃
    if not db.is_registered(stcd):
        db.discard(stcd, topic, payload, "测站未注册")
        print(f"[DROP] {stcd} {elem}={val} 未注册", flush=True)
        return

    try:
        with db.conn() as c:
            with c.cursor() as cur:
                cur.execute("""INSERT INTO ob_data (stcd,elem,ts,val,qc,raw)
                               VALUES (%s,%s,%s,%s,%s,%s)
                               ON CONFLICT (stcd,elem,ts) DO NOTHING""",
                            (stcd, elem, ts, float(val), qc,
                             __import__("psycopg2").extras.Json(payload)))
    except Exception as e:  # noqa: BLE001
        db.log("error", f"入库失败 {e}", stcd)
        return

    db.upsert_latest(stcd, elem, ts, float(val))
    db.touch_station(stcd)
    check_warning(stcd, elem, ts, float(val))
    print(f"[OK] {stcd} {elem}={val} @ {ts}", flush=True)


def main():
    cli = mqtt.Client(client_id="hydro-collector")
    if config.MQTT.get("username"):
        cli.username_pw_set(config.MQTT["username"], config.MQTT["password"])
    cli.on_connect = on_connect
    cli.on_message = on_message
    while True:
        try:
            cli.connect(config.MQTT["host"], config.MQTT["port"], keepalive=30)
            cli.loop_forever()
        except Exception as e:  # noqa: BLE001
            print(f"[MQTT] 连接失败 {e}，5 s 后重试", flush=True)
            time.sleep(5)


if __name__ == "__main__":
    main()
