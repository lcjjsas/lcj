# 头屯河上游流域水文自动测报系统 · 数据平台

## 一、启动

```bat
cd toutun_hydro\platform
docker compose up -d                       :: PostgreSQL + Mosquitto
set PYTHONPATH=..\pylibs
python seed_history.py                     :: 生成 7 天演示数据（可跳过）
python collector.py                        :: MQTT 采集服务（另开窗口）
python app.py                              :: 网站，浏览器打开 http://127.0.0.1:8000
```

登录：**admin / admin123**

## 二、MQTT 参数

| 项 | 值 |
|---|---|
| Broker 地址 | `127.0.0.1`（局域网 `192.168.1.9`） |
| 端口 | `1883`（TCP）／`9001`（WebSocket） |
| 账号/密码 | 当前开放匿名（`allow_anonymous true`） |
| 上行主题 | `hydro/{站码}/{要素}`，如 `hydro/TT01/Z` |
| 订阅通配 | `hydro/+/+` |
| QoS | 1 |

报文（统一 JSON）：

```json
{"stcd":"TT01","elem":"Z","ts":"2026-12-10 16:30:00","val":1.86,"qc":0}
```

MQTTX 配置：新建连接 → Host `127.0.0.1`、Port `1883` → 订阅 `hydro/+/+`；
发报文时 Topic 填 `hydro/TT01/Z`，Payload 粘贴上面 JSON。

## 三、数据库参数

| 项 | 值 |
|---|---|
| 主机 | `127.0.0.1` |
| 端口 | `5432` |
| 数据库 | `hydro` |
| 用户 | `hydro` |
| 密码 | `Hydro@2026` |
| 连接串 | `postgresql://hydro:Hydro@2026@127.0.0.1:5432/hydro` |

Navicat / DBeaver / pgAdmin 均可直连。容器内也可 `docker exec -it hydro-pg psql -U hydro -d hydro`。

## 四、表结构

见 `db/schema.sql`，共 8 张表：`sys_user`、`st_register`、`st_station`、`ob_data`、
`ob_latest`、`sys_discard`、`al_warning`、`sys_log`。

## 五、注册机制

1. 用户在「测站管理 → 新增测站」填写站码、名称，并在地图上点选位置；
2. 提交后写入 `st_register`（status=pending）；
3. 管理员在「待审核」中通过后，写入 `st_station`（生产表）；
4. 采集服务只接收 `st_station` 中存在的站码，其余报文写入 `sys_discard` 并丢弃；
5. 前端所有页面只查询 `st_station`，未注册测站不会出现。

## 六、高德地图

在 `config.py` 中填入 `AMAP_KEY`（Web 端 JS API Key），测站拾取即切换为高德地图，
坐标自动由 GCJ-02 转 WGS84；未填时退化为本地影像底图选点。

---

## 七、接入老师提供的数据源（当前使用）

| 项 | 雨量 | 径流 |
|---|---|---|
| Broker | 73pd35526.goho.co:12056 | 同左 |
| 账号 | rain_readonly | runoff_readonly |
| 密码 | <由课程提供，设置环境变量 RAIN_MQTT_PWD> | <设置环境变量 RUNOFF_MQTT_PWD> |
| 主题 | Rain/# | Runoff/# |
| 站数 | RG001–RG070 | JL001–JL050 |

启动：python seed_provider.py（登记 120 站）→ python collector_provider.py（订阅两个账号）。

报文归一化：

| 原始字段 | 内部要素 | 说明 |
|---|---|---|
| rainfallMm | P | 本轮雨量 mm |
| waterLevelM | Z | 水位 m |
| dischargeM3s | Q | 流量 m³/s |

雨强、流速、断面等字段随 ob_data.raw 保存。

**注意**：源报文没有经纬度，seed_provider.py 生成的站址是按流域范围和河网推算的示意位置，
拿到实测坐标后直接 UPDATE st_station SET lon=,lat= WHERE stcd= 即可。
## 八、和风天气（QWeather）

1. 打开 https://console.qweather.com ，注册后选「免费订阅 · 开发版」
2. 创建项目 → 添加 Key（Web API）
3. 把 Key 粘贴到 platform/qweather.key 文件里（只放 Key 一行，不要引号），保存后**刷新页面即可**，不用重启

也可以设环境变量 QWEATHER_KEY，或直接改 config.py 的 QWEATHER_KEY。

- 免费版每天 1000 次调用，本站缓存 10 分钟，一天最多 144 次
- 免费版主机是 devapi.qweather.com（config 里可改）
- 城市位置：87.20,43.73（头屯河区），在 config.QWEATHER_LOCATION 修改
已配置（2026-12-12）：
- qweather.key：API Key
- qweather.host：
36vhjth59.re.qweatherapi.com（控制台里的专属 API Host）

天气数据：实时天气 /v7/weather/now、三天预报 /v7/weather/3d、空气质量 /airquality/v1/current/{lat}/{lon}。