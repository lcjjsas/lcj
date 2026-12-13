# -*- coding: utf-8 -*-
"""头屯河上游流域水文自动测报系统 —— Web 服务端（Flask）。"""
import csv
import io
import json
import os
import random
import threading
import time
from datetime import datetime, timedelta

from flask import Flask, jsonify, render_template, request, send_file

import config
import db
from pyproj import Transformer

_TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32645", always_xy=True)

app = Flask(__name__, static_folder="static", template_folder="templates")
LIVE = os.environ.get("LIVE", "1") == "1"

# 水库水位—库容示意曲线（真实工程应使用设计院提供的 Z-V 曲线）
def reservoir_storage(z):
    if z is None:
        return 0.0
    ratio = max(0.0, min(1.0, z / 2.7))
    v = 1261.0 * (ratio ** 0.9)
    return round(v, 0)


def latest_map():
    out = {}
    for r in db.latest_all():
        out.setdefault(r["stcd"], {})[r["elem"]] = r
    return out


def station_rows():
    lm = latest_map()
    rows = []
    now = datetime.now()
    for st in db.stations():
        latest = lm.get(st["stcd"], {})
        vals = {k: round(v["val"], 2) if v["val"] is not None else None
                for k, v in latest.items()}
        tms = [v["tm"] for v in latest.values()]
        last = max(tms) if tms else None
        online = False
        if last:
            try:
                dt = now - datetime.strptime(last, "%Y-%m-%d %H:%M:%S")
                online = dt.total_seconds() < 900
            except Exception:
                online = False
        alarm = False
        for elem in ("P", "Z", "Q"):
            if vals.get(elem) is None:
                continue
            lv = config.DEFAULT_THRESHOLDS.get(elem, [])
            if lv and vals[elem] >= lv[0][1]:
                alarm = True
        ux, uy = _TO_UTM.transform(st["lgtd"], st["lttd"])
        rows.append(dict(stcd=st["stcd"], stnm=st["stnm"], sttp=st["sttp"],
                         lgtd=st["lgtd"], lttd=st["lttd"], x=ux, y=uy, elev=st["dtmel"],
                         area=st["ctrl_area"], comm=st["comm"], note=st["note"],
                         vals=vals, last=last,
                         state=("alarm" if alarm else ("online" if online else "offline"))))
    return rows


def _live_loop():
    """每 5 s 给每个站追加一条观测，模拟实时在线。"""
    while True:
        time.sleep(5)
        try:
            lm = latest_map()
            tm = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            batch = []
            for st in db.stations():
                latest = lm.get(st["stcd"], {})
                for elem in config.TYPE_ELEMENTS.get(st["sttp"], []):
                    base = latest.get(elem, {}).get("val")
                    if base is None:
                        base = {"P": 0.1, "Z": 1.2, "Q": 8.0, "T": 5.0,
                                "AT": 5.0, "E": 1.0, "PH": 8.0, "TB": 12.0,
                                "EC": 400.0, "DO": 8.0, "NH3N": 0.3}.get(elem, 1.0)
                    noise = {"P": 0.08, "Z": 0.012, "Q": 0.35, "T": 0.05,
                             "AT": 0.08, "E": 0.05, "PH": 0.03, "TB": 0.6,
                             "EC": 3.0, "DO": 0.05, "NH3N": 0.01}.get(elem, 0.02)
                    batch.append((st["stcd"], elem, tm,
                                  round(max(0.0, base + random.gauss(0, noise)), 3), 0))
            db.insert_many_raw(batch, src="live")
        except Exception:
            pass


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/config")
def api_config():
    with open(os.path.join(app.static_folder, "img", "basemap.json"), encoding="utf-8") as f:
        bm = json.load(f)
    return jsonify(dict(basemap=bm, elements=config.ELEMENTS,
                        station_types=config.STATION_TYPES,
                        thresholds=config.DEFAULT_THRESHOLDS))


@app.route("/api/stations")
def api_stations():
    rows = station_rows()
    return jsonify(rows)


@app.route("/api/station/<code>")
def api_station(code):
    st = db.station(code)
    if not st:
        return jsonify({"error": "not found"}), 404
    return jsonify(dict(station=st, devices=db.devices(code),
                        sensors=db.sensors(code)))


@app.route("/api/series")
def api_series():
    stcd = request.args.get("stcd", "TT01")
    elem = request.args.get("elem", "Z")
    days = int(request.args.get("days", 7))
    t1 = datetime.now()
    t0 = t1 - timedelta(days=days)
    rows = db.series(stcd, elem, t0.strftime("%Y-%m-%d %H:%M:%S"),
                     t1.strftime("%Y-%m-%d %H:%M:%S"), limit=200000)
    # 降采样到小时，保证前端流畅
    bucket = {}
    for r in rows:
        h = r["tm"][:13] + ":00:00"
        bucket.setdefault(h, []).append(r["val"])
    tms = sorted(bucket)
    vals = [round(sum(bucket[t]) / len(bucket[t]), 3) for t in tms]
    if elem == "P":
        vals = [round(sum(bucket[t]), 2) for t in tms]
    return jsonify(dict(stcd=stcd, elem=elem, tm=tms, val=vals))


@app.route("/api/series_multi")
def api_multi():
    stcds = [s for s in request.args.get("stcds", "").split(",") if s]
    elem = request.args.get("elem", "Z")
    days = int(request.args.get("days", 7))
    t1 = datetime.now()
    t0 = t1 - timedelta(days=days)
    out = []
    names = {s["stcd"]: s["stnm"] for s in db.stations()}
    for stcd in stcds[:8]:
        rows = db.series(stcd, elem, t0.strftime("%Y-%m-%d %H:%M:%S"),
                         t1.strftime("%Y-%m-%d %H:%M:%S"), limit=200000)
        bucket = {}
        for r in rows:
            h = r["tm"][:13] + ":00:00"
            bucket.setdefault(h, []).append(r["val"])
        tms = sorted(bucket)
        vals = [round(sum(bucket[t]) / len(bucket[t]), 3) for t in tms]
        out.append(dict(stcd=stcd, name=names.get(stcd, stcd), tm=tms, val=vals))
    return jsonify(out)


@app.route("/api/overview")
def api_overview():
    rows = station_rows()
    online = sum(1 for r in rows if r["state"] in ("online", "alarm"))
    tt01 = next((r for r in rows if r["stcd"] == "TT01"), None)
    res = next((r for r in rows if r["stcd"] == "TT22"), None)
    z = tt01["vals"].get("Z") if tt01 else None
    zr_stage = res["vals"].get("Z") if res else None
    zr = zr_stage
    return jsonify(dict(
        n_station=len(rows), online=online,
        online_rate=round(online / max(len(rows), 1) * 100, 1),
        z_outlet=z, q_outlet=(tt01["vals"].get("Q") if tt01 else None),
        reservoir_z=zr, reservoir_v=reservoir_storage(zr),
        data_time=max((r["last"] or "") for r in rows),
    ))


@app.route("/api/warnings")
def api_warnings():
    names = {s["stcd"]: s["stnm"] for s in db.stations()}
    rows = db.warnings(300)
    for r in rows:
        r["stnm"] = names.get(r["stcd"], r["stcd"])
        r["elem_name"] = config.ELEMENTS.get(r["elem"], (r["elem"], ""))[0]
    return jsonify(rows)


@app.route("/api/threshold", methods=["POST"])
def api_threshold():
    body = request.get_json(force=True)
    stcd, elem, level, thr = body["stcd"], body["elem"], body["level"], float(body["thr"])
    with db.conn() as c:
        c.execute("""INSERT OR REPLACE INTO cfg_threshold (stcd,elem,level,thr)
                     VALUES (?,?,?,?)""", (stcd, elem, level, thr))
    return jsonify({"ok": True})


@app.route("/api/export")
def api_export():
    stcd = request.args.get("stcd", "TT01")
    elem = request.args.get("elem", "Z")
    days = int(request.args.get("days", 7))
    fmt = request.args.get("fmt", "csv")
    t1 = datetime.now()
    t0 = t1 - timedelta(days=days)
    rows = db.series(stcd, elem, t0.strftime("%Y-%m-%d %H:%M:%S"),
                     t1.strftime("%Y-%m-%d %H:%M:%S"), limit=200000)
    if fmt == "xlsx":
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = f"{stcd}_{elem}"
        ws.append(["站码", "要素", "时间", "数值", "质量码"])
        for r in rows:
            ws.append([stcd, elem, r["tm"], r["val"], r["qc"]])
        bio = io.BytesIO()
        wb.save(bio)
        bio.seek(0)
        return send_file(bio, as_attachment=True,
                         download_name=f"{stcd}_{elem}.xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["站码", "要素", "时间", "数值", "质量码"])
    for r in rows:
        w.writerow([stcd, elem, r["tm"], r["val"], r["qc"]])
    data = "\ufeff" + buf.getvalue()
    return send_file(io.BytesIO(data.encode("utf-8")), as_attachment=True,
                     download_name=f"{stcd}_{elem}.csv", mimetype="text/csv")


if __name__ == "__main__":
    if LIVE:
        threading.Thread(target=_live_loop, daemon=True).start()
    app.run(host="127.0.0.1", port=5000, debug=False)


