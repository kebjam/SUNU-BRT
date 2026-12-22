from contextlib import contextmanager
from queue import LifoQueue

import pymysql
from flask import current_app

SQL_MODE = "STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION,ERROR_FOR_DIVISION_BY_ZERO,NO_ZERO_DATE,NO_ZERO_IN_DATE"
_pool = LifoQueue()
for _ in range(2):
    _pool.put(None)


def connect(params):
    return pymysql.connect(**params, charset="utf8mb4", sql_mode=SQL_MODE, autocommit=False,
                           cursorclass=pymysql.cursors.DictCursor, connect_timeout=10)


@contextmanager
def tx():
    """Curseur dans une transaction : commit si tout va bien, sinon rollback."""
    conn = _pool.get(timeout=15)
    try:
        if conn is None:
            conn = connect(current_app.config["DB"])
        else:
            conn.ping(reconnect=True)
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        if conn is not None:
            try:
                conn.rollback()
            except pymysql.Error:
                conn = None
        raise
    finally:
        _pool.put(conn)


def query(sql, args=()):
    with tx() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def execute(sql, args=()):
    with tx() as cur:
        cur.execute(sql, args)
        return cur.lastrowid
