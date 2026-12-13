# -*- coding: utf-8 -*-
"""通过 MQTT 发送测试报文：已注册站正常入库，未注册站被丢弃。

用法：python send_test.py [broker_host] [port]
"""
import json
import sys
import time
from datetime import datetime

import paho.mqtt.client as mqtt

import config

HOST = sys.argv[1] if len(sys.argv) > 1 else config.MQTT["host"]
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else config.MQTT["port"]


def main():
    cli = mqtt.Client(client_id="hydro-tester")
    cli.connect(HOST, PORT, keepalive=30)
    cli.loop_start()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    samples = [
        ("TT01", "Z", 1.86),          # 已注册水文站
        ("TT01", "Q", 42.5),
        ("TT05", "P", 3.4),           # 已注册雨量站
        ("TT27", "PH", 8.12),         # 已注册水质站
        ("TT99", "Z", 9.99),          # 未注册，应被丢弃
        ("XX01", "P", 88.8),          # 未注册，应被丢弃
    ]
    for stcd, elem, val in samples:
        topic = f"hydro/{stcd}/{elem}"
        payload = json.dumps({"stcd": stcd, "elem": elem, "ts": now,
                              "val": val, "qc": 0}, ensure_ascii=False)
        cli.publish(topic, payload, qos=1)
        print("发送", topic, payload, flush=True)
        time.sleep(0.4)
    time.sleep(1)
    cli.loop_stop()
    cli.disconnect()


if __name__ == "__main__":
    main()
