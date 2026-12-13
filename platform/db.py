# -*- coding: utf-8 -*-
"""PostgreSQL 访问封装。"""
import contextlib

import psycopg2
import psycopg2.extras

import config


@contextlib.contextmanager
def conn():
    c = psycopg2.connect(**config.DB)
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def q(sql, args=None, one=False):
    with conn() as c:
        with c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, args or ())
            rows = cur.fetchall()
    return (rows[0] if rows else None) if one else [dict(r) for r in rows]


def x(sql, args=None):
    with conn() as c:
        with c.cursor() as cur:
            cur.execute(sql, args or ())
            return cur.rowcount


def is_registered(stcd):
    """系统只认生产表里已审核的测站。"""
    r = q("SELECT 1 FROM st_station WHERE stcd=%s", (stcd,), one=True)
    return r is not None


def upsert_latest(stcd, elem, ts, val):
    with conn() as c:
        with c.cursor() as cur:
            cur.execute("""
                INSERT INTO ob_latest (stcd, elem, ts, val) VALUES (%s,%s,%s,%s)
                ON CONFLICT (stcd, elem) DO UPDATE
                   SET ts=EXCLUDED.ts, val=EXCLUDED.val""",
                        (stcd, elem, ts, val))


def touch_station(stcd):
    with conn() as c:
        with c.cursor() as cur:
            cur.execute("""UPDATE st_station SET last_seen=now(), online=true
                           WHERE stcd=%s""", (stcd,))


def log(kind, msg, stcd=None):
    with conn() as c:
        with c.cursor() as cur:
            cur.execute("INSERT INTO sys_log (stcd, kind, msg) VALUES (%s,%s,%s)",
                        (stcd, kind, msg))


def discard(stcd, topic, payload, reason):
    with conn() as c:
        with c.cursor() as cur:
            cur.execute("""INSERT INTO sys_discard (stcd, topic, payload, reason)
                           VALUES (%s,%s,%s,%s)""",
                        (stcd, topic, psycopg2.extras.Json(payload), reason))
