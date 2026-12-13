# 头屯河上游流域水文自动测报系统

课程设计项目：以天山北坡头屯河出山口以上山区（控制面积 1433.9 km²）为对象，
从 DEM 流域分析开始，完成站网规划、遥测站点设计、数据传输方案，并实现一套
可运行的自动测报数据平台（MQTT 采集 → PostgreSQL 存储 → Web 展示）。

## 一、完成内容

| 模块 | 说明 |
|---|---|
| 流域分析 | 30 m Copernicus DEM，D8 流向、汇流累积、河网提取、子流域划分（9 个一级 / 39 个二级） |
| 站网规划 | 27 处遥测站：水文 1、水位 5、支流控制 2、雨量 17、水质 1、气象 1 |
| 站点设计 | 雨量站、径流站的组成、选型、技术参数、RS485/Modbus 接口、报文格式 |
| 数据传输 | 4G + 北斗混合组网、费用比较、MQTT 协议选型、Mosquitto 平台配置 |
| 数据平台 | Flask + PostgreSQL + MQTT 的 Web 系统：驾驶舱、流域地图、实时监控、查询、测站管理、用户管理 |
| 报告 | 需求分析、遥测站点、数据传输等章节（见 `docs/`） |

## 二、目录结构

```
scripts/        DEM 处理、水文分析、制图、报告生成脚本（Python）
platform/       数据平台：Flask 网站 + MQTT 采集 + PostgreSQL
  ├─ app.py              Web 服务
  ├─ collector_provider.py  MQTT 订阅入库
  ├─ db/schema.sql       数据库结构
  ├─ docker-compose.yml  PostgreSQL + Mosquitto
  ├─ templates/          页面模板
  └─ static/             前端资源
system/         单机演示版（Flask + SQLite + 模拟器）
data/vector/    流域边界、子流域、河网、站点（GeoPackage）
figures/        报告图件与系统截图
docs/           课程设计报告
```

## 三、运行平台

前置：Docker Desktop、Python 3.9+

```bash
cd platform
docker compose up -d            # PostgreSQL 16 + Mosquitto
pip install -r requirements.txt

python seed_provider.py         # 登记 120 个测站
python collector_provider.py    # 启动 MQTT 采集
python app.py                   # 网站 http://127.0.0.1:8000
```

Windows 下可直接双击 `platform/启动平台.bat`。

数据库连接：`postgresql://hydro:Hydro@2026@127.0.0.1:5432/hydro`

## 四、数据来源

- 地形：Copernicus DEM GLO-30（4 幅，30 m）
- 影像底图：天地图影像瓦片
- 实时数据：课程提供的 MQTT 数据源（`Rain/#` 70 站、`Runoff/#` 50 站）
- 天气：和风天气 API（实时、三天预报、空气质量）

## 五、系统截图

| 驾驶舱 | 流域地图 |
|---|---|
| ![](figures/_ui_dash.png) | ![](figures/_ui_map.png) |

| 实时监控 | 测站管理 |
|---|---|
| ![](figures/_ui_monitor.png) | ![](figures/_ui_stations.png) |

## 六、说明

- 数据库口令、MQTT 账号、和风天气 Key 等敏感信息未提交到仓库，
  参考 `platform/qweather.key.example` 自行配置。
- 大体积中间数据（DEM 原始瓦片、栅格成果、等高线 SHP、pgdata）未上传，
  可由 `scripts/` 中的脚本重新生成。
