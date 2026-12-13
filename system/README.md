# 头屯河上游流域水文自动测报系统（课程设计程序）

对应任务书 1.1～1.4 与 4.1（3）的要求：**站网规划 → 数据采集传输 → 数据库 → Web 展示**，
全部可运行、可演示，无需真实传感器。

---

## 一、快速启动

```bat
cd toutun_hydro\system
set PYTHONPATH=..\pylibs
python seed.py        :: 建库 + 生成 7 天模拟数据（约 1 分钟）
python app.py         :: 启动 Web，浏览器打开 http://127.0.0.1:5000
```

依赖已放在 `..\pylibs`（flask / paho-mqtt / pyserial / openpyxl / pyproj 等）。
若在新机器上安装：`pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple`

启动后每 5 秒自动追加一条新观测（模拟在线），页面每 8 秒自动刷新在线状态。

---

## 二、实现内容

| 任务书条目 | 实现文件 | 说明 |
|---|---|---|
| 1.1 站网规划 | `config.py` | 27 处站点：水文站 1、水位站 5、雨量站 17、水质站 1、气象站 1、支流控制站 2 |
| 1.2 采集传输 | `simulator.py` | Modbus RTU 帧（03 功能码 + CRC16）、MQTT 发布、北斗信道、断点续传 |
| 1.3 数据存储 | `db.py`、`seed.py` | SQLite，8 张表，CRUD + 小时汇总 + 四色告警 |
| 1.4 Web 展示 | `app.py`、`templates/index.html` | Leaflet 一张图 + ECharts 曲线 + 表格 + 导出 + 预警 |
| 4.1(3) 源码 | 本目录 | 含 README、requirements.txt |

### 1. 数据采集链路

```
翻斗雨量计/雷达水位计 ──RS485(Modbus RTU)──► RTU ──4G/北斗──► 中心服务器
                                                    │
                                              断网时本地缓存
```

- **Modbus RTU**：`build_read_frame()` 生成 `01 03 00 00 00 01 + CRC16`，
  从站响应 `01 03 02 xx xx + CRC16`，`parse_response()` 校验 CRC 后解出寄存器值。
  每次采集都真实走一遍"编码→发帧→响应→CRC 校验→解析"，不是假数据直插。
- **MQTT**：`MqttPublisher` 优先连 `127.0.0.1:1883`；没有 Broker 时自动降级为
  本地 topic 文件（`data/outbox/mqtt_topics.jsonl`），答辩现场无 EMQX 也能演示。
- **断点续传**：`StoreAndForward` 在网络中断窗口（默认 11-27 12:00～14:00）把报文
  压入 `pending.jsonl`，恢复后逐条补传并记 `sys_log`，本次演示缓存 1000 条、补传 1000 条。

### 2. 数据库（8 张表）

`st_station` 测站、`st_device` 设备档案、`st_sensor` 传感器、`ob_data_raw` 原始观测、
`ob_data_hour` 小时汇总、`ob_water_quality` 水质、`al_warning` 告警、
`sys_log` 运行日志、`cfg_threshold` 阈值配置。

质量控制：`ob_data_raw.qc` 字段（0 正常 / 1 可疑 / 2 缺失 / 3 插补），
唯一索引 `(stcd, elem, tm)` 保证重复上传幂等。

### 3. Web 功能

- **一张图**：DEM 渲染底图（晕渲 + 高程配色 + 河网）+ 27 个站点按状态着色
  （绿=正常、红=告警、灰=离线），点击弹出站点详情。
- **指标卡片**：站点总数、在线率、出山口当前水位、水库蓄水量（示意换算）。
- **测站一览**：站码/站名/类型/高程/最新值/状态，点击联动图表。
- **分析图表**：水位过程线（面积图）、雨量柱状图、多站对比、预警列表。
- **导出**：CSV / Excel（openpyxl）。
- **预警**：按 1 h 雨量、水位、流量阈值自动生成蓝/黄/橙/红四级告警，阈值可改。

### 4. 演示数据

7 天（11-24～11-30）5 分钟步长，共 8 万余条。雨量按 4 场暴雨过程生成，
水位经线性水库汇流后归一化到设计洪峰（出山口 1.0～2.4 m），流量按水位—流量关系推算。
水库蓄水量按 `V = 1261×(Z/2.7)^0.9` 示意换算，正式设计应改用工程 Z-V 曲线。

---

## 三、目录结构

```
system/
├─ config.py         站点清单、要素编码、阈值、设备型号
├─ db.py             SQLite 建表与增删改查
├─ simulator.py      Modbus RTU / MQTT / 断点续传 / 降雨-径流模拟
├─ seed.py           建库、主数据、生成 7 天数据、小时汇总、告警
├─ make_basemap.py   DEM 渲染一张图底图（static/img/dem_basin.png）
├─ app.py            Flask 服务与 API
├─ templates/index.html
├─ static/js|css     Leaflet、ECharts（本地文件，离线可用）
└─ data/hydro.db     数据库（seed.py 生成）
```

## 四、API 一览

| 接口 | 说明 |
|---|---|
| `GET /api/overview` | 卡片指标 |
| `GET /api/stations` | 站点列表 + 最新值 + 状态 |
| `GET /api/station/<stcd>` | 单站详情（设备、传感器） |
| `GET /api/series?stcd=&elem=&days=` | 单要素时间序列（小时降采样） |
| `GET /api/series_multi?stcds=&elem=` | 多站对比 |
| `GET /api/warnings` | 告警列表 |
| `POST /api/threshold` | 修改阈值 |
| `GET /api/export?stcd=&elem=&fmt=csv\|xlsx` | 数据导出 |

## 五、截图

见 `../output/figures/`：`web_仪表盘.png`、`web_雨量.png`、`web_预警.png`、`web_多站对比.png`。
