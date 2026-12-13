# -*- coding: utf-8 -*-
"""SQLite 数据库：建表、初始化、增删改查与质量控制。

表结构参照 SL/T 809 的命名习惯，涵盖：测站、设备、传感器、原始观测、
小时汇总、水质、告警与运行日志。
"""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import config

SCHEMA = """
PRAGMA journal_mode=WAL;

-- 测站基本表
CREATE TABLE IF NOT EXISTS st_station (
    stcd      TEXT PRIMARY KEY,          -- 站码
    stnm      TEXT NOT NULL,             -- 站名
    sttp      TEXT NOT NULL,             -- 站类 PP/WL/HY/WQ/MET
    lgtd      REAL NOT NULL,             -- 经度
    lttd      REAL NOT NULL,             -- 纬度
    dtmel     REAL,                      -- 高程 m
    ctrl_area REAL,                      -- 控制面积 km2
    comm      TEXT,                      -- 通信方式
    addr      TEXT,                      -- 站址
    bgdt      TEXT,                      -- 建站日期
    status    INTEGER DEFAULT 1,         -- 1 正常 0 停用
    note      TEXT
);

-- 设备档案表
CREATE TABLE IF NOT EXISTS st_device (
    devcd     TEXT PRIMARY KEY,
    stcd      TEXT NOT NULL,
    devtp     TEXT,                      -- 设备类型
    model     TEXT,                      -- 型号
    vender    TEXT,                      -- 厂商
    instdt    TEXT,                      -- 安装日期
    comm      TEXT,                      -- 通信方式
    status    INTEGER DEFAULT 1,
    FOREIGN KEY (stcd) REFERENCES st_station(stcd)
);

-- 传感器表
CREATE TABLE IF NOT EXISTS st_sensor (
    sncd      TEXT PRIMARY KEY,
    devcd     TEXT NOT NULL,
    stcd      TEXT NOT NULL,
    elem      TEXT NOT NULL,             -- 要素编码 P/Z/Q/T/...
    unit      TEXT,
    rng       TEXT,                      -- 量程
    acc       TEXT,                      -- 精度
    status    INTEGER DEFAULT 1,
    FOREIGN KEY (devcd) REFERENCES st_device(devcd)
);

-- 原始观测表
CREATE TABLE IF NOT EXISTS ob_data_raw (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    stcd      TEXT NOT NULL,
    elem      TEXT NOT NULL,
    tm        TEXT NOT NULL,             -- ISO 时间
    val       REAL,
    qc        INTEGER DEFAULT 0,         -- 0 正常 1 可疑 2 缺失 3 插补
    src       TEXT,                      -- mqtt / modbus / beidou / sim
    recv_tm   TEXT
);
CREATE INDEX IF NOT EXISTS ix_raw_st_tm ON ob_data_raw(stcd, elem, tm);
CREATE UNIQUE INDEX IF NOT EXISTS ux_raw ON ob_data_raw(stcd, elem, tm);

-- 小时汇总表
CREATE TABLE IF NOT EXISTS ob_data_hour (
    stcd      TEXT NOT NULL,
    elem      TEXT NOT NULL,
    tm        TEXT NOT NULL,
    val       REAL,
    PRIMARY KEY (stcd, elem, tm)
);

-- 水质表
CREATE TABLE IF NOT EXISTS ob_water_quality (
    stcd      TEXT NOT NULL,
    tm        TEXT NOT NULL,
    ph        REAL, tb REAL, ec REAL, do_ REAL, nh3n REAL, wt REAL,
    qc        INTEGER DEFAULT 0,
    PRIMARY KEY (stcd, tm)
);

-- 告警表
CREATE TABLE IF NOT EXISTS al_warning (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    stcd      TEXT NOT NULL,
    elem      TEXT NOT NULL,
    level     TEXT NOT NULL,             -- 蓝色/黄色/橙色/红色
    thr       REAL,
    val       REAL,
    tm        TEXT NOT NULL,
    status    TEXT DEFAULT '未处理',
    note      TEXT
);

-- 运行日志（采集、补传、设备状态）
CREATE TABLE IF NOT EXISTS sys_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    tm        TEXT NOT NULL,
    stcd      TEXT,
    kind      TEXT,                      -- collect/retry/offline/online/error
    msg       TEXT
);

-- 阈值配置
CREATE TABLE IF NOT EXISTS cfg_threshold (
    stcd      TEXT NOT NULL,
    elem      TEXT NOT NULL,
    level     TEXT NOT NULL,
    thr       REAL NOT NULL,
    PRIMARY KEY (stcd, elem, level)
);
"""


@contextmanager
def conn():
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init_db(reset=False):
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    if reset and os.path.exists(config.DB_PATH):
        for suf in ("", "-wal", "-shm"):
            p = config.DB_PATH + suf
            if os.path.exists(p):
                os.remove(p)
    with conn() as c:
        c.executescript(SCHEMA)


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- 写入
def upsert_station(st):
    with conn() as c:
        c.execute("""INSERT OR REPLACE INTO st_station
            (stcd,stnm,sttp,lgtd,lttd,dtmel,ctrl_area,comm,addr,bgdt,status,note)
            VALUES (?,?,?,?,?,?,?,?,?,?,1,?)""",
                  (st["code"], st["name"], st["type"], st["lon"], st["lat"],
                   st["elev"], st["area"], st["comm"], "", "2026-12-01", st.get("note", "")))


def upsert_device(devcd, stcd, devtp, model, vender, comm):
    with conn() as c:
        c.execute("""INSERT OR REPLACE INTO st_device
            (devcd,stcd,devtp,model,vender,instdt,comm,status)
            VALUES (?,?,?,?,?,?,?,1)""",
                  (devcd, stcd, devtp, model, vender, "2026-12-01", comm))


def upsert_sensor(sncd, devcd, stcd, elem, unit, rng="", acc=""):
    with conn() as c:
        c.execute("""INSERT OR REPLACE INTO st_sensor
            (sncd,devcd,stcd,elem,unit,rng,acc,status) VALUES (?,?,?,?,?,?,?,1)""",
                  (sncd, devcd, stcd, elem, unit, rng, acc))


def insert_raw(stcd, elem, tm, val, qc=0, src="sim"):
    """单条入库；重复时间点按覆盖处理。返回是否新增。"""
    with conn() as c:
        cur = c.execute("""INSERT INTO ob_data_raw (stcd,elem,tm,val,qc,src,recv_tm)
                           VALUES (?,?,?,?,?,?,?)
                           ON CONFLICT(stcd,elem,tm) DO UPDATE SET
                             val=excluded.val, qc=excluded.qc, recv_tm=excluded.recv_tm""",
                        (stcd, elem, tm, val, qc, src, now()))
        return cur.rowcount


def insert_many_raw(rows, src="sim"):
    """批量入库 rows = [(stcd, elem, tm, val, qc), ...]"""
    with conn() as c:
        c.executemany("""INSERT INTO ob_data_raw (stcd,elem,tm,val,qc,src,recv_tm)
                         VALUES (?,?,?,?,?,?,?)
                         ON CONFLICT(stcd,elem,tm) DO UPDATE SET
                           val=excluded.val, qc=excluded.qc, recv_tm=excluded.recv_tm""",
                      [(s, e, t, v, q, src, now()) for s, e, t, v, q in rows])


def upsert_hour(stcd, elem, tm, val):
    with conn() as c:
        c.execute("""INSERT OR REPLACE INTO ob_data_hour (stcd,elem,tm,val)
                     VALUES (?,?,?,?)""", (stcd, elem, tm, val))


def insert_wq(stcd, tm, **kw):
    with conn() as c:
        c.execute("""INSERT OR REPLACE INTO ob_water_quality
            (stcd,tm,ph,tb,ec,do_,nh3n,wt,qc) VALUES (?,?,?,?,?,?,?,?,0)""",
                  (stcd, tm, kw.get("ph"), kw.get("tb"), kw.get("ec"),
                   kw.get("do_"), kw.get("nh3n"), kw.get("wt")))


def add_warning(stcd, elem, level, thr, val, tm, note=""):
    with conn() as c:
        c.execute("""INSERT INTO al_warning (stcd,elem,level,thr,val,tm,status,note)
                     VALUES (?,?,?,?,?,?, '未处理', ?)""",
                  (stcd, elem, level, thr, val, tm, note))


def add_log(kind, msg, stcd=None):
    with conn() as c:
        c.execute("INSERT INTO sys_log (tm,stcd,kind,msg) VALUES (?,?,?,?)",
                  (now(), stcd, kind, msg))


# ---------------------------------------------------------------- 查询
def stations():
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM st_station ORDER BY stcd")]


def station(code):
    with conn() as c:
        r = c.execute("SELECT * FROM st_station WHERE stcd=?", (code,)).fetchone()
        return dict(r) if r else None


def devices(code):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM st_device WHERE stcd=? ORDER BY devcd", (code,))]


def sensors(code):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM st_sensor WHERE stcd=? ORDER BY elem", (code,))]


def series(stcd, elem, t0, t1, limit=5000):
    with conn() as c:
        return [dict(r) for r in c.execute(
            """SELECT tm,val,qc FROM ob_data_raw
               WHERE stcd=? AND elem=? AND tm BETWEEN ? AND ?
               ORDER BY tm LIMIT ?""", (stcd, elem, t0, t1, limit))]


def latest_all():
    """每站每要素的最新一条观测（用于一张图与卡片）。"""
    with conn() as c:
        rows = c.execute("""
            SELECT r.stcd, r.elem, r.val, r.tm
            FROM ob_data_raw r
            JOIN (SELECT stcd, elem, MAX(tm) mx FROM ob_data_raw GROUP BY stcd, elem) m
              ON r.stcd=m.stcd AND r.elem=m.elem AND r.tm=m.mx
        """).fetchall()
        return [dict(x) for x in rows]


def warnings(limit=100):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM al_warning ORDER BY tm DESC LIMIT ?", (limit,))]


def stats():
    with conn() as c:
        n_raw = c.execute("SELECT COUNT(*) FROM ob_data_raw").fetchone()[0]
        n_st = c.execute("SELECT COUNT(*) FROM st_station").fetchone()[0]
        n_warn = c.execute("SELECT COUNT(*) FROM al_warning").fetchone()[0]
        return dict(raw=n_raw, stations=n_st, warnings=n_warn)
