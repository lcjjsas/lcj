# -*- coding: utf-8 -*-
"""头屯河上游流域水文自动测报系统 —— 全局配置与站点清单。"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(BASE)
DATA = os.path.join(PROJ, "data")
WORK = os.path.join(DATA, "work")
DB_PATH = os.path.join(BASE, "data", "hydro.db")
STATIC_IMG = os.path.join(BASE, "static", "img")
OUTBOX = os.path.join(BASE, "data", "outbox")

# 要素编码（参照 SL/T 809 习惯）
ELEMENTS = {
    "P": ("降水量", "mm"),
    "Z": ("水位", "m"),
    "Q": ("流量", "m³/s"),
    "T": ("水温", "℃"),
    "AT": ("气温", "℃"),
    "RH": ("相对湿度", "%"),
    "WS": ("风速", "m/s"),
    "E": ("蒸发量", "mm"),
    "PH": ("pH", ""),
    "TB": ("浊度", "NTU"),
    "EC": ("电导率", "μS/cm"),
    "DO": ("溶解氧", "mg/L"),
    "NH3N": ("氨氮", "mg/L"),
}

STATION_TYPES = {
    "PP": "雨量站",
    "WL": "水位站",
    "HY": "水文站",
    "WQ": "水质站",
    "MET": "气象站",
}

# 各站类监测要素
TYPE_ELEMENTS = {
    "PP": ["P"],
    "WL": ["Z", "T"],
    "HY": ["Z", "Q", "T"],
    "WQ": ["PH", "TB", "EC", "DO", "NH3N", "T"],
    "MET": ["AT", "RH", "WS", "E"],
}

# 预警阈值（可按站点覆盖）
DEFAULT_THRESHOLDS = {
    "P": [("蓝色", 10.0), ("黄色", 20.0), ("橙色", 35.0), ("红色", 50.0)],   # 1h 雨量 mm
    "Z": [("蓝色", 2.0), ("黄色", 3.0), ("橙色", 4.0), ("红色", 5.0)],       # 水位 m（相对基面）
    "Q": [("蓝色", 50.0), ("黄色", 100.0), ("橙色", 200.0), ("红色", 350.0)],  # 流量 m³/s
}


def load_stations():
    """站点清单：已有 21 个自动站 + 按任务书补充的专用站/支流控制站。"""
    with open(os.path.join(WORK, "stations.json"), encoding="utf-8") as f:
        base = json.load(f)

    out = []
    for r in base:
        kind = {"水文站": "HY", "水位站": "WL", "雨量站": "PP"}[r["kind"]]
        out.append(dict(code=r["code"], name=r["name"], type=kind,
                        lon=r["lon"], lat=r["lat"], elev=r["elev_m"],
                        area=r.get("ctrl_area_km2", 0.0),
                        comm=("北斗" if "北斗" in r.get("comm", "") and "4G" not in r.get("comm", "")
                              else "4G+北斗"),
                        note=r.get("note", "")))

    # ---- 按任务书要求补充：水库上下游专用站、支流控制站、水质站、气象站 ----
    extra = [
        dict(code="TT22", name="头屯河水库库尾水位站", type="WL",
             lon=87.2053, lat=43.7378, elev=1032, area=1425.0, comm="4G+北斗",
             note="水库上游专用站，监测入库水位"),
        dict(code="TT23", name="头屯河水库坝下水位站", type="WL",
             lon=87.2210, lat=43.7189, elev=1015, area=1433.9, comm="4G+北斗",
             note="水库下游专用站，监测下泄流量与河道水位"),
        dict(code="TT24", name="头屯河1号支流控制站", type="WL",
             lon=87.1750, lat=43.5040, elev=1840, area=458.4, comm="北斗",
             note="支流汇口控制站（1 号子流域出口）"),
        dict(code="TT25", name="头屯河2号支流控制站", type="WL",
             lon=86.9790, lat=43.3120, elev=2680, area=357.9, comm="北斗",
             note="支流汇口控制站（2 号子流域出口）"),
        dict(code="TT26", name="出山口自动气象站", type="MET",
             lon=87.2180, lat=43.7240, elev=1028, area=0.0, comm="4G+北斗",
             note="蒸发、气温、湿度、风速综合观测"),
        dict(code="TT27", name="头屯河水源地水质站", type="WQ",
             lon=87.1620, lat=43.5480, elev=1520, area=1155.0, comm="4G+北斗",
             note="饮用水源地水质加密站（pH、浊度、电导率、溶解氧、氨氮）"),
    ]
    out.extend(extra)
    return out


def station_elements(st):
    return TYPE_ELEMENTS[st["type"]]


def device_model(st):
    """按站类给出设备与仪器型号（选型说明见报告）。"""
    if st["type"] == "PP":
        return [("翻斗式雨量计", "SL3-1", "0.2 mm 分辨力，-40℃ 低温型", "P"),
                ("遥测终端机", "YCZ-2A", "4G/北斗双模，本地 32 MB 缓存", None)]
    if st["type"] == "WL":
        return [("雷达水位计", "RD-800", "非接触式，量程 20 m，精度 ±1 cm", "Z"),
                ("水温传感器", "PT1000", "-40～60℃，±0.2℃", "T"),
                ("遥测终端机", "YCZ-2A", "4G/北斗双模", None)]
    if st["type"] == "HY":
        return [("雷达水位计", "RD-800", "非接触式，量程 20 m", "Z"),
                ("走航式 ADCP", "RiverRay", "含沙量适应性好", "Q"),
                ("水温传感器", "PT1000", "-40～60℃", "T"),
                ("遥测终端机", "YCZ-2A", "4G/北斗双模", None)]
    if st["type"] == "WQ":
        return [("多参数水质仪", "YSI-EXO2", "pH/浊度/电导率/溶解氧/氨氮", "PH"),
                ("遥测终端机", "YCZ-2A", "4G/北斗双模", None)]
    return [("自动气象站", "WS-600", "气温/湿度/风速/蒸发", "AT"),
            ("遥测终端机", "YCZ-2A", "4G/北斗双模", None)]
