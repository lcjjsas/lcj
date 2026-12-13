-- 头屯河上游流域水文自动测报系统 —— 数据库结构
-- PostgreSQL 16

-- 用户表
CREATE TABLE IF NOT EXISTS sys_user (
    id          serial PRIMARY KEY,
    username    varchar(32) UNIQUE NOT NULL,
    passwd      varchar(128) NOT NULL,
    realname    varchar(32),
    role        varchar(16) DEFAULT 'viewer',      -- admin / operator / viewer
    enabled     boolean DEFAULT true,
    created_at  timestamptz DEFAULT now()
);

-- 测站注册表（用户提交，待审核）
CREATE TABLE IF NOT EXISTS st_register (
    id          serial PRIMARY KEY,
    stcd        varchar(16) UNIQUE NOT NULL,
    stnm        varchar(64) NOT NULL,
    sttp        varchar(8)  NOT NULL,              -- PP/WL/HY/WQ/MET
    lon         double precision NOT NULL,
    lat         double precision NOT NULL,
    addr        varchar(128),
    owner       varchar(32),
    status      varchar(12) DEFAULT 'pending',     -- pending/approved/rejected
    created_at  timestamptz DEFAULT now(),
    audited_at  timestamptz,
    note        varchar(255)
);

-- 生产表：审核通过后的测站档案（系统只认这张表）
CREATE TABLE IF NOT EXISTS st_station (
    stcd        varchar(16) PRIMARY KEY,
    stnm        varchar(64) NOT NULL,
    sttp        varchar(8)  NOT NULL,
    lon         double precision,
    lat         double precision,
    addr        varchar(128),
    online      boolean DEFAULT false,
    last_seen   timestamptz,
    created_at  timestamptz DEFAULT now()
);

-- 观测数据（只接收已注册测站的报文）
CREATE TABLE IF NOT EXISTS ob_data (
    id          bigserial PRIMARY KEY,
    stcd        varchar(16) NOT NULL,
    elem        varchar(8)  NOT NULL,              -- P/Z/Q/T/PH/TB/EC/DO/NH3N/AT/RH/WS/E
    ts          timestamptz NOT NULL,
    val         double precision,
    qc          smallint DEFAULT 0,
    raw         jsonb,
    recv_at     timestamptz DEFAULT now(),
    UNIQUE (stcd, elem, ts)
);
CREATE INDEX IF NOT EXISTS ix_ob_st_ts ON ob_data (stcd, ts DESC);
CREATE INDEX IF NOT EXISTS ix_ob_ts    ON ob_data (ts DESC);
CREATE INDEX IF NOT EXISTS ix_ob_elem  ON ob_data (elem, ts DESC);

-- 最新值（实时监控与驾驶舱）
CREATE TABLE IF NOT EXISTS ob_latest (
    stcd        varchar(16),
    elem        varchar(8),
    ts          timestamptz,
    val         double precision,
    PRIMARY KEY (stcd, elem)
);

-- 未注册站报文丢弃日志
CREATE TABLE IF NOT EXISTS sys_discard (
    id          bigserial PRIMARY KEY,
    stcd        varchar(16),
    topic       varchar(128),
    payload     jsonb,
    reason      varchar(64),
    ts          timestamptz DEFAULT now()
);

-- 告警
CREATE TABLE IF NOT EXISTS al_warning (
    id          bigserial PRIMARY KEY,
    stcd        varchar(16),
    elem        varchar(8),
    level       varchar(8),
    thr         double precision,
    val         double precision,
    ts          timestamptz,
    status      varchar(12) DEFAULT '未处理'
);

-- 运行日志
CREATE TABLE IF NOT EXISTS sys_log (
    id          bigserial PRIMARY KEY,
    ts          timestamptz DEFAULT now(),
    stcd        varchar(16),
    kind        varchar(16),
    msg         varchar(255)
);

-- 初始用户：admin / admin123
INSERT INTO sys_user (username, passwd, realname, role)
VALUES ('admin', '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9',
        '系统管理员', 'admin')
ON CONFLICT (username) DO NOTHING;
-- 说明：上面是字符串 "admin123" 的 SHA-256

-- 初始测站（27 处，已注册状态）
INSERT INTO st_station (stcd, stnm, sttp, lon, lat, addr) VALUES
('TT01','头屯河出山口控制水文站','HY',87.21418,43.72541,'出山口（水库断面）'),
('TT02','头屯河干流水位站1号','WL',86.92481,43.38119,'干流 25% 流程'),
('TT03','头屯河干流水位站2号','WL',86.97931,43.49255,'干流 50% 流程'),
('TT04','头屯河干流水位站3号','WL',87.10595,43.60208,'干流 75% 流程'),
('TT05','1号子流域雨量站','PP',87.17683,43.56475,'1 号子流域'),
('TT06','1号子流域雨量站-2','PP',87.15662,43.50617,'1 号子流域'),
('TT07','1号子流域雨量站-3','PP',87.15916,43.48428,'1 号子流域'),
('TT08','1号子流域雨量站-4','PP',87.17503,43.45292,'1 号子流域'),
('TT09','2号子流域雨量站','PP',87.01000,43.33339,'2 号子流域'),
('TT10','2号子流域雨量站-2','PP',86.95120,43.27827,'2 号子流域'),
('TT11','2号子流域雨量站-3','PP',86.87611,43.29820,'2 号子流域'),
('TT12','2号子流域雨量站-4','PP',86.98412,43.25640,'2 号子流域'),
('TT13','3号子流域雨量站','PP',87.21268,43.61791,'3 号子流域'),
('TT14','3号子流域雨量站-2','PP',87.20478,43.59010,'3 号子流域'),
('TT15','3号子流域雨量站-3','PP',87.26773,43.53783,'3 号子流域'),
('TT16','4号子流域雨量站','PP',86.75660,43.21778,'4 号子流域'),
('TT17','4号子流域雨量站-2','PP',86.78981,43.22595,'4 号子流域'),
('TT18','5号子流域雨量站','PP',86.74817,43.38092,'5 号子流域'),
('TT19','6号子流域雨量站','PP',87.12036,43.56186,'6 号子流域'),
('TT20','7号子流域雨量站','PP',87.17423,43.69334,'7 号子流域'),
('TT21','8号子流域雨量站','PP',87.27357,43.68072,'8 号子流域'),
('TT22','头屯河水库库尾水位站','WL',87.20530,43.73780,'水库库尾'),
('TT23','头屯河水库坝下水位站','WL',87.22100,43.71890,'水库坝下'),
('TT24','头屯河1号支流控制站','WL',87.17500,43.50400,'1 号支流汇口'),
('TT25','头屯河2号支流控制站','WL',86.97900,43.31200,'2 号支流汇口'),
('TT26','出山口自动气象站','MET',87.21800,43.72400,'出山口'),
('TT27','头屯河水源地水质站','WQ',87.16200,43.54800,'水源地保护区')
ON CONFLICT (stcd) DO NOTHING;

INSERT INTO st_register (stcd, stnm, sttp, lon, lat, addr, owner, status, audited_at)
SELECT stcd, stnm, sttp, lon, lat, addr, 'admin', 'approved', now() FROM st_station
ON CONFLICT (stcd) DO NOTHING;
