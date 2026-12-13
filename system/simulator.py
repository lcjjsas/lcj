# -*- coding: utf-8 -*-
"""数据采集链路模拟：Modbus RTU 帧、MQTT 发布、断点续传（本地缓存 + 补传）。

真实部署时把 ModbusChannel 换成 pyserial 的串口对象、把 MqttPublisher 换成
连到 EMQX 的 paho 客户端即可，上层解析与入库代码不用改。
"""
import json
import os
import random
import struct
import time
from datetime import datetime, timedelta

import config

random.seed(20261201)

# ------------------------------------------------------------------ Modbus RTU
def crc16(data: bytes) -> bytes:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return struct.pack("<H", crc)


def build_read_frame(slave: int, start: int, count: int) -> bytes:
    """功能码 03：读保持寄存器。"""
    body = struct.pack(">BHH", 0x03, start, count)
    pdu = bytes([slave]) + body
    return pdu + crc16(pdu)


def build_response(slave: int, values) -> bytes:
    """从站响应：寄存器值按 16 位整数编码（雨量 ×10，水位 ×1000）。"""
    payload = b"".join(struct.pack(">H", int(v) & 0xFFFF) for v in values)
    pdu = bytes([slave, 0x03, len(payload)]) + payload
    return pdu + crc16(pdu)


def parse_response(frame: bytes):
    """解析响应帧，校验 CRC，返回寄存器整数列表；异常返回 None。"""
    if len(frame) < 5:
        return None
    body, crc = frame[:-2], frame[-2:]
    if crc16(body) != crc:
        return None
    if body[1] != 0x03:
        return None
    n = body[2]
    payload = body[3:3 + n]
    return list(struct.unpack(">" + "H" * (n // 2), payload))


class ModbusChannel:
    """把一次「请求—响应」封装成通道；串口模式下换成 ser.write/read。"""

    def __init__(self, slave=1, simulate=True, port=None, baud=9600):
        self.slave = slave
        self.simulate = simulate
        self.port = port
        self.ser = None
        if not simulate and port:
            import serial  # pyserial
            self.ser = serial.Serial(port, baud, timeout=1)

    def read_registers(self, start, count, values):
        req = build_read_frame(self.slave, start, count)
        if self.ser:
            self.ser.write(req)
            resp = self.ser.read(5 + 2 * count)
        else:
            resp = build_response(self.slave, values)      # 模拟从站
        return parse_response(resp)


# ------------------------------------------------------------------ MQTT
class MqttPublisher:
    """优先连真实 Broker；连不上则写入本地 topic 文件（离线演示）。"""

    def __init__(self, host="127.0.0.1", port=1883, topic="hydro/toutun"):
        self.topic = topic
        self.connected = False
        self.client = None
        self.file_topic = os.path.join(config.OUTBOX, "mqtt_topics.jsonl")
        os.makedirs(config.OUTBOX, exist_ok=True)
        try:
            import paho.mqtt.client as mqtt
            self.client = mqtt.Client(client_id="toutun_rtu")
            self.client.connect(host, port, keepalive=10)
            self.client.loop_start()
            self.connected = True
        except Exception:
            self.client = None

    def publish(self, payload: dict):
        text = json.dumps(payload, ensure_ascii=False)
        if self.connected and self.client:
            self.client.publish(f"{self.topic}/{payload['stcd']}", text, qos=1)
        else:
            with open(self.file_topic, "a", encoding="utf-8") as f:
                f.write(text + "\n")

    def close(self):
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()


# ------------------------------------------------------------------ 断点续传
class StoreAndForward:
    """网络中断时把报文写入本地队列文件；恢复后按时间顺序补传。"""

    def __init__(self, path=None):
        self.path = path or os.path.join(config.OUTBOX, "pending.jsonl")
        os.makedirs(config.OUTBOX, exist_ok=True)

    def push(self, payload):
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def size(self):
        if not os.path.exists(self.path):
            return 0
        with open(self.path, encoding="utf-8") as f:
            return sum(1 for _ in f)

    def flush(self, publish):
        """逐条补传，返回补传条数。"""
        if not os.path.exists(self.path):
            return 0
        n = 0
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    publish(json.loads(line))
                    n += 1
        os.remove(self.path)
        return n


# ------------------------------------------------------------------ 数据生成
STORM_EVENTS = [
    # (起报小时, 历时 h, 峰值强度 mm/h)
    (26, 6, 9.5),
    (74, 4, 14.0),
    (122, 8, 7.0),
    (158, 3, 18.0),
]


def rain_series(t0, hours=168, step_min=5):
    """生成逐 5 min 降水序列：若干场暴雨 + 随机小雨。"""
    n = hours * 60 // step_min
    out = [0.0] * n
    for start_h, dur_h, peak in STORM_EVENTS:
        s = int(start_h * 60 / step_min)
        d = int(dur_h * 60 / step_min)
        for k in range(d):
            if 0 <= s + k < n:
                x = k / max(d - 1, 1)
                shape = (x ** 1.6) * ((1 - x) ** 1.2) * 6.0      # 双峰型过程线
                out[s + k] += peak * shape * (step_min / 60) * random.uniform(0.85, 1.15)
    for i in range(n):
        if random.random() < 0.03:
            out[i] += random.uniform(0.05, 0.4)
    return out


def level_from_rain(rain, z0=1.00, tau=14.0, peak=2.70, q_base=6.0):
    """线性水库汇流：先算响应过程，再归一化到设计洪峰水位。"""
    s, ss = 0.0, []
    for p in rain:
        s = s * (1 - 1 / tau) + p
        ss.append(s)
    mx = max(ss) or 1.0
    return [round(z0 + (peak - z0) * (v / mx) ** 0.85 + random.gauss(0, 0.008), 3)
            for v in ss]


def flow_from_level(z, z0=1.00, a=95.0, b=1.70):
    h = max(z - z0, 0.01)
    return round(6 + a * h ** b, 2)


# ------------------------------------------------------------------ 采集主流程
def collect_cycle(channel, publisher, saf, stcd, elem, value, raw_reg, tm, online=True):
    """一次采集：读帧 → 解包 → 组报文 → 发布；离线时进补传队列。"""
    regs = channel.read_registers(0, 1, [raw_reg])
    if regs is None:
        return None
    payload = dict(stcd=stcd, elem=elem, tm=tm, val=value, raw=regs[0])
    if online:
        publisher.publish(payload)
    else:
        saf.push(payload)
    return payload


def demo_protocol_trace(stcd="TT01"):
    """打印一条完整链路：请求帧 → 响应帧 → 解析结果。"""
    ch = ModbusChannel(slave=1)
    req = build_read_frame(1, 0, 2)
    resp = build_response(1, [1234, 5678])
    vals = parse_response(resp)
    print("请求帧:", req.hex(" ").upper())
    print("响应帧:", resp.hex(" ").upper())
    print("解析寄存器:", vals, "→ 水位", vals[0] / 1000.0, "m")
    print("CRC 校验:", "通过" if vals else "失败")
    return vals

