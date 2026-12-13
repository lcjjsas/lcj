# -*- coding: utf-8 -*-
"""头屯河遥测系统 Web 平台（Flask + PostgreSQL）。"""
import csv
import time
import gzip
import hashlib
import io
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, Response, flash, jsonify, redirect, render_template,
                   request, send_file, session, url_for)
from pyproj import Transformer

import config
import db

app = Flask(__name__)
app.secret_key = "toutun-hydro-2026-secret"

TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32645", always_xy=True)
TO_WGS = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)


def sha256(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def login_required(f):
    @wraps(f)
    def g(*a, **kw):
        if not session.get("user"):
            return redirect(url_for("login"))
        return f(*a, **kw)
    return g


def admin_required(f):
    @wraps(f)
    def g(*a, **kw):
        if session.get("role") != "admin":
            flash("需要管理员权限")
            return redirect(url_for("dashboard"))
        return f(*a, **kw)
    return g


@app.context_processor
def inject():
    return dict(elem_name=config.ELEM_NAME, sttp_name=config.STTP_NAME, tk=config.TIANDITU_KEY,
                user=session.get("user"), role=session.get("role"),
                now=datetime.now().strftime("%Y-%m-%d %H:%M"))


# ------------------------------------------------------------------ 登录
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username", "").strip()
        p = request.form.get("password", "")
        row = db.q("SELECT * FROM sys_user WHERE username=%s AND enabled", (u,), one=True)
        if row and row["passwd"] == sha256(p):
            session["user"] = row["username"]
            session["role"] = row["role"]
            session["realname"] = row["realname"]
            db.log("login", "登录成功", u)
            return redirect(url_for("dashboard"))
        flash("用户名或密码错误")
    return render_template("login.html")


@app.route("/_devlogin")
def devlogin():
    """仅用于本机截图演示，生产环境请勿开启。"""
    if os.environ.get("DEV_LOGIN") != "1":
        return ("not enabled", 404)
    session["user"] = "admin"
    session["role"] = "admin"
    session["realname"] = "系统管理员"
    return redirect(request.args.get("next", "/"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------------ 页面
@app.route("/")
@login_required
def dashboard():
    return render_template("dashboard.html")


@app.route("/monitor")
@login_required
def monitor():
    return render_template("monitor.html")


@app.route("/map")
@login_required
def basin_map():
    return render_template("basinmap.html")


@app.route("/query")
@login_required
def query():
    st = db.q("SELECT stcd,stnm,sttp FROM st_station ORDER BY stcd")
    return render_template("query.html", stations=st)


@app.route("/stations")
@login_required
def stations_page():
    return render_template("stations.html", amap_key=config.AMAP_KEY)


@app.route("/users")
@login_required
@admin_required
def users_page():
    return render_template("users.html")


# ------------------------------------------------------------------ API
@app.route("/api/overview")
def api_overview():
    n = db.q("SELECT count(*) c FROM st_station", one=True)["c"]
    online = db.q("""SELECT count(*) c FROM st_station
                     WHERE last_seen > now() - interval '30 minutes'""", one=True)["c"]
    z = db.q("SELECT avg(val) val FROM ob_latest WHERE elem='Z'", one=True)
    q = db.q("SELECT avg(val) val FROM ob_latest WHERE elem='Q'", one=True)
    rain = db.q("""SELECT coalesce(avg(s),0) s FROM (
                    SELECT stcd, sum(val) s FROM ob_data
                    WHERE elem='P' AND ts > now() - interval '24 hours'
                    GROUP BY stcd) t""", one=True)
    return jsonify(n=n, online=online,
                   rate=round(online / n * 100, 1) if n else 0,
                   z=float(z["val"]) if z else None,
                   q=float(q["val"]) if q else None,
                   rain24=round(float(rain["s"] or 0), 1))


@app.route("/api/rain24")
def api_rain24():
    rows = db.q("""SELECT to_char(b,'HH24:MI') h, round(avg(s)::numeric,3) v FROM (
                     SELECT stcd,
                            date_trunc('hour', ts)
                              + floor(extract(minute from ts)/10)*interval '10 min' b,
                            sum(val) s
                     FROM ob_data WHERE elem='P' AND ts > now() - interval '24 hours'
                     GROUP BY stcd, b) t GROUP BY b ORDER BY b""")
    return jsonify(rows)


@app.route("/api/runoff")
def api_runoff():
    rows = db.q("""SELECT to_char(b,'MM-DD HH24:MI') h, round(avg(val)::numeric,2) v FROM (
                     SELECT date_trunc('hour', ts)
                              + floor(extract(minute from ts)/10)*interval '10 min' b, val
                     FROM ob_data WHERE elem='Q'
                       AND ts > now() - interval '48 hours') t
                   GROUP BY b ORDER BY b""")
    return jsonify(rows)


@app.route("/api/stations")
def api_stations():
    rows = db.q("""SELECT s.*, 
                     (SELECT val FROM ob_latest l WHERE l.stcd=s.stcd AND l.elem='Z') z,
                     (SELECT val FROM ob_latest l WHERE l.stcd=s.stcd AND l.elem='Q') q,
                     (SELECT val FROM ob_latest l WHERE l.stcd=s.stcd AND l.elem='P') p,
                     (SELECT ts  FROM ob_latest l WHERE l.stcd=s.stcd AND l.elem='Z') tz
                   FROM st_station s ORDER BY s.stcd""")
    for r in rows:
        r["online"] = bool(r["last_seen"] and
                           (datetime.now(r["last_seen"].tzinfo) - r["last_seen"]).total_seconds() < 1800)
        r["last_seen"] = r["last_seen"].strftime("%Y-%m-%d %H:%M") if r["last_seen"] else ""
        r["created_at"] = r["created_at"].strftime("%Y-%m-%d") if r["created_at"] else ""
        r["tz"] = r["tz"].strftime("%Y-%m-%d %H:%M") if r["tz"] else ""
        r["x"], r["y"] = TO_UTM.transform(r["lon"], r["lat"])
        for k in ("z", "q", "p"):
            r[k] = float(r[k]) if r[k] is not None else None
    return jsonify(rows)


@app.route("/api/series")
def api_series():
    stcd = request.args.get("stcd", "TT01")
    elem = request.args.get("elem", "Z")
    hours = int(request.args.get("hours", 48))
    rows = db.q("""SELECT to_char(date_trunc('hour', ts),'MM-DD HH24:00') h,
                          round(avg(val)::numeric,3) v
                   FROM ob_data WHERE stcd=%s AND elem=%s
                     AND ts > now() - (%s || ' hours')::interval
                   GROUP BY date_trunc('hour', ts) ORDER BY 1""",
                (stcd, elem, hours))
    return jsonify(rows)


@app.route("/api/query")
def api_query():
    stcd = request.args.get("stcd", "")
    elem = request.args.get("elem", "")
    t0 = request.args.get("t0", "")
    t1 = request.args.get("t1", "")
    limit = min(int(request.args.get("limit", 500)), 5000)
    sql = "SELECT stcd,elem,ts,val,qc FROM ob_data WHERE 1=1"
    args = []
    if stcd:
        sql += " AND stcd=%s"; args.append(stcd)
    if elem:
        sql += " AND elem=%s"; args.append(elem)
    if t0:
        sql += " AND ts >= %s"; args.append(t0)
    if t1:
        sql += " AND ts <= %s"; args.append(t1)
    sql += " ORDER BY ts DESC LIMIT %s"; args.append(limit)
    rows = db.q(sql, tuple(args))
    for r in rows:
        r["ts"] = r["ts"].strftime("%Y-%m-%d %H:%M:%S")
    return jsonify(rows)


@app.route("/api/export")
def api_export():
    rows = api_query().get_json()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["站码", "要素", "时间", "数值", "质量码"])
    for r in rows:
        w.writerow([r["stcd"], r["elem"], r["ts"], r["val"], r["qc"]])
    data = "\ufeff" + buf.getvalue()
    return send_file(io.BytesIO(data.encode("utf-8")), as_attachment=True,
                     download_name="hydro_query.csv", mimetype="text/csv")


_WX_CACHE = {"ts": 0, "data": None}
KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qweather.key")
HOST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qweather.host")


def _qw_host():
    """API Host：环境变量/配置 > qweather.host 文件 > 默认 devapi。"""
    if os.environ.get("QWEATHER_HOST"):
        return os.environ["QWEATHER_HOST"].strip()
    if os.path.exists(HOST_FILE):
        try:
            with open(HOST_FILE, encoding="utf-8") as f:
                h = f.read().strip()
            if h:
                return h
        except Exception:
            pass
    return config.QWEATHER_HOST


def _qw_key():
    """Key 优先级：环境变量/配置 > platform/qweather.key 文件（改文件不用重启）。"""
    if config.QWEATHER_KEY:
        return config.QWEATHER_KEY.strip()
    if os.path.exists(KEY_FILE):
        try:
            with open(KEY_FILE, encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            return ""
    return ""


def _qw_get(path, params):
    """调用和风天气 API，返回 dict；失败抛异常（带可读原因）。"""
    q = dict(params)
    q["key"] = _qw_key()
    url = f"https://{_qw_host()}{path}?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": "hydro-platform/1.0",
                                               "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raw = e.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        try:
            err = json.loads(raw.decode("utf-8"))["error"]
            raise RuntimeError(f"{err.get('title')}：{err.get('detail')}")
        except (ValueError, KeyError):
            raise RuntimeError(f"HTTP {e.code}") from None
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    d = json.loads(raw.decode("utf-8"))
    if "code" in d and d["code"] != "200":
        raise RuntimeError(f"和风返回 code={d['code']}")
    return d


def _qweather_payload():
    loc = config.QWEATHER_LOCATION
    now = _qw_get("/v7/weather/now", {"location": loc})["now"]
    daily = _qw_get("/v7/weather/3d", {"location": loc})["daily"]
    aqi = None
    try:
        lat, lon = loc.split(",")[1].strip(), loc.split(",")[0].strip()
        d = _qw_get(f"/airquality/v1/current/{lat}/{lon}", {})
        idx = d["indexes"][0]
        aqi = {"aqi": idx.get("aqiDisplay") or str(idx.get("aqi")),
               "category": idx.get("category")}
    except Exception:
        pass
    fc = [{"date": d["fxDate"][5:], "tmax": d["tempMax"], "tmin": d["tempMin"],
           "text": d["textDay"]} for d in daily[:3]]
    return dict(ok=True, source="qweather", city=config.QWEATHER_CITY,
                temp=now["temp"], text=now["text"], humidity=now["humidity"],
                wind=f"{now['windDir']}{now['windScale']}级",
                feels=now.get("feelsLike"), vis=now.get("vis"),
                aqi=(aqi or {}).get("aqi"), aqi_cat=(aqi or {}).get("category"),
                obs=now.get("obsTime", ""), forecast=fc)


@app.route("/api/weather")
def api_weather():
    # 1) 和风天气（优先）
    if _qw_key():
        if _WX_CACHE["data"] and time.time() - _WX_CACHE["ts"] < 600:
            return jsonify(_WX_CACHE["data"])
        try:
            data = _qweather_payload()
            _WX_CACHE["ts"] = time.time()
            _WX_CACHE["data"] = data
            return jsonify(data)
        except Exception as e:  # noqa: BLE001
            return jsonify(ok=False, source="qweather", city=config.QWEATHER_CITY,
                           temp="--", text="和风天气获取失败", humidity="--",
                           wind="--", msg=str(e))

    # 2) 高德天气
    if config.AMAP_KEY:
        try:
            url = ("https://restapi.amap.com/v3/weather/weatherInfo?"
                   + urllib.parse.urlencode({"key": config.AMAP_KEY,
                                             "city": "650106", "extensions": "base"}))
            with urllib.request.urlopen(url, timeout=6) as r:
                d = json.loads(r.read().decode("utf-8"))
            live = d["lives"][0]
            return jsonify(ok=True, source="amap", city=live["city"],
                           temp=live["temperature"], text=live["weather"],
                           humidity=live["humidity"],
                           wind=live["winddirection"] + live["windpower"] + "级",
                           time=live["reporttime"])
        except Exception as e:  # noqa: BLE001
            return jsonify(ok=False, msg=str(e), city="头屯河区", temp="--",
                           text="--", humidity="--", wind="--")

    # 3) 站点实测兜底
    rows = db.q("""SELECT l.elem, l.val FROM ob_latest l
                   JOIN st_station s ON s.stcd=l.stcd
                   WHERE s.sttp='MET' AND l.elem IN ('AT','RH','WS')""")
    m = {r["elem"]: float(r["val"]) for r in rows}
    if not m:
        return jsonify(ok=False, source="none", city="头屯河区",
                       temp="--", text="未配置天气服务", humidity="--",
                       wind="--", msg="请配置和风天气 Key")
    return jsonify(ok=True, source="station", city="头屯河区",
                   temp=(f"{m['AT']:.1f}" if 'AT' in m else "--"),
                   text="站点实测", humidity=(f"{m['RH']:.0f}" if 'RH' in m else "--"),
                   wind=(f"{m['WS']:.1f} m/s" if 'WS' in m else "--"))


# ---------------------------------------------------------------- 测站管理
@app.route("/api/register", methods=["POST"])
def api_register():
    d = request.get_json(force=True)
    lon, lat = float(d["lon"]), float(d["lat"])
    if d.get("utm"):
        lon, lat = TO_WGS.transform(float(d["utm_x"]), float(d["utm_y"]))
    try:
        db.x("""INSERT INTO st_register (stcd,stnm,sttp,lon,lat,addr,owner,status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,'pending')""",
             (d["stcd"].strip(), d["stnm"].strip(), d["sttp"], lon, lat,
              d.get("addr", ""), session.get("user")))
    except Exception as e:  # noqa: BLE001
        return jsonify(ok=False, msg=f"站码重复或格式错误：{e}")
    db.log("register", f"提交测站 {d['stcd']}", d["stcd"])
    return jsonify(ok=True)


@app.route("/api/utm2wgs")
def api_utm2wgs():
    x = float(request.args["x"])
    y = float(request.args["y"])
    lon, lat = TO_WGS.transform(x, y)
    return jsonify(lon=lon, lat=lat)


@app.route("/api/reg_list")
def api_reg_list():
    rows = db.q("""SELECT r.*, u.realname FROM st_register r
                   LEFT JOIN sys_user u ON u.username=r.owner
                   ORDER BY (r.status='pending') DESC, r.created_at DESC""")
    for r in rows:
        r["created_at"] = r["created_at"].strftime("%Y-%m-%d %H:%M")
        r["audited_at"] = r["audited_at"].strftime("%Y-%m-%d %H:%M") if r["audited_at"] else ""
    return jsonify(rows)


@app.route("/api/approve", methods=["POST"])
def api_approve():
    if session.get("role") not in ("admin", "operator"):
        return jsonify(ok=False, msg="无审核权限")
    d = request.get_json(force=True)
    stcd, act = d["stcd"], d["action"]
    row = db.q("SELECT * FROM st_register WHERE stcd=%s", (stcd,), one=True)
    if not row:
        return jsonify(ok=False, msg="记录不存在")
    if act == "approve":
        db.x("""INSERT INTO st_station (stcd,stnm,sttp,lon,lat,addr)
                VALUES (%s,%s,%s,%s,%s,%s)
                ON CONFLICT (stcd) DO UPDATE SET stnm=EXCLUDED.stnm,
                  sttp=EXCLUDED.sttp, lon=EXCLUDED.lon, lat=EXCLUDED.lat,
                  addr=EXCLUDED.addr""",
             (row["stcd"], row["stnm"], row["sttp"], row["lon"], row["lat"], row["addr"]))
        db.x("UPDATE st_register SET status='approved', audited_at=now() WHERE stcd=%s",
             (stcd,))
        db.log("approve", f"审核通过 {stcd}", stcd)
    else:
        db.x("UPDATE st_register SET status='rejected', audited_at=now() WHERE stcd=%s",
             (stcd,))
        db.log("reject", f"驳回 {stcd}", stcd)
    return jsonify(ok=True)


@app.route("/api/discard_stats")
def api_discard_stats():
    rows = db.q("""SELECT stcd, reason, count(*) c, max(ts) last
                   FROM sys_discard GROUP BY stcd, reason
                   ORDER BY c DESC LIMIT 20""")
    for r in rows:
        r["last"] = r["last"].strftime("%m-%d %H:%M")
    return jsonify(rows)


# ---------------------------------------------------------------- 用户管理
@app.route("/api/users")
def api_users():
    rows = db.q("""SELECT id,username,realname,role,enabled,
                          to_char(created_at,'YYYY-MM-DD') d FROM sys_user ORDER BY id""")
    return jsonify(rows)


@app.route("/api/user_add", methods=["POST"])
def api_user_add():
    if session.get("role") != "admin":
        return jsonify(ok=False, msg="无权限")
    d = request.get_json(force=True)
    try:
        db.x("""INSERT INTO sys_user (username,passwd,realname,role)
                VALUES (%s,%s,%s,%s)""",
             (d["username"], sha256(d["password"]), d.get("realname", ""),
              d.get("role", "viewer")))
    except Exception as e:  # noqa: BLE001
        return jsonify(ok=False, msg=str(e))
    return jsonify(ok=True)


@app.route("/api/user_toggle", methods=["POST"])
def api_user_toggle():
    if session.get("role") != "admin":
        return jsonify(ok=False, msg="无权限")
    d = request.get_json(force=True)
    db.x("UPDATE sys_user SET enabled = NOT enabled WHERE id=%s", (d["id"],))
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)




