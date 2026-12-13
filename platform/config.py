# -*- coding: utf-8 -*-
"""平台配置：数据库、MQTT、地图。"""
import os

BASE = os.path.dirname(os.path.abspath(__file__))

DB = dict(host="127.0.0.1", port=5432, dbname="hydro",
          user="hydro", password="Hydro@2026")

MQTT = dict(host="127.0.0.1", port=1883, topic="hydro/+/+",
            username=None, password=None)

# 高德 JS API Key（在 https://console.amap.com 申请 Web端(JS API)），
# 填在这里即可启用高德地图拾取；留空则退化为本地影像底图选点。
AMAP_KEY = os.environ.get("AMAP_KEY", "")

# 天地图影像/注记瓦片（用于地图底图）
TIANDITU_KEY = os.environ.get("TIANDITU_KEY", "f1a5b2c434607d3ebf3552166c3b4dc3")

# 告警阈值：elem -> [(level, thr), ...]
THRESHOLDS = {
    "P": [("蓝色", 10.0), ("黄色", 20.0), ("橙色", 35.0), ("红色", 50.0)],
    "Z": [("蓝色", 2.0), ("黄色", 3.0), ("橙色", 4.0), ("红色", 5.0)],
    "Q": [("蓝色", 50.0), ("黄色", 100.0), ("橙色", 200.0), ("红色", 350.0)],
}

ELEM_NAME = {
    "P": ("降水量", "mm"), "Z": ("水位", "m"), "Q": ("流量", "m³/s"),
    "T": ("水温", "℃"), "AT": ("气温", "℃"), "RH": ("相对湿度", "%"),
    "WS": ("风速", "m/s"), "E": ("蒸发量", "mm"), "PH": ("pH", ""),
    "TB": ("浊度", "NTU"), "EC": ("电导率", "μS/cm"), "DO": ("溶解氧", "mg/L"),
    "NH3N": ("氨氮", "mg/L"),
}

STTP_NAME = {"PP": "雨量站", "WL": "水位站", "HY": "水文站",
             "WQ": "水质站", "MET": "气象站"}


# ---------------- 和风天气（QWeather） ----------------
# 在 https://console.qweather.com 申请免费"开发版"Key，填到下面（或设环境变量 QWEATHER_KEY）
QWEATHER_KEY = os.environ.get("QWEATHER_KEY", "")
QWEATHER_HOST = os.environ.get("QWEATHER_HOST", "devapi.qweather.com")  # 免费版用 devapi
QWEATHER_LOCATION = "87.20,43.73"     # 头屯河区（经度,纬度）
QWEATHER_CITY = "头屯河区"
