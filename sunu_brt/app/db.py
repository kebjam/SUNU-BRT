from contextlib import contextmanager
from queue import LifoQueue

import pymysql
from flask import current_app, g

SQL_MODE = "STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION,ERROR_FOR_DIVISION_BY_ZERO,NO_ZERO_DATE,NO_ZERO_IN_DATE"
_pool = LifoQueue()
for _ in range(2):
    _pool.put(None)


def connect(params):
    return pymysql.connect(**params, charset="utf8mb4", sql_mode=SQL_MODE, autocommit=False, init_command="SET time_zone='+00:00'",
                           cursorclass=pymysql.cursors.DictCursor, connect_timeout=10)


def _connexion():
    """Une seule connexion par requête web, rendue au pool à la fin."""
    if g.get("db") is None:
        conn = _pool.get(timeout=15)
        try:
            if conn is None:
                conn = connect(current_app.config["DB"])
            else:
                conn.ping(reconnect=True)
        except Exception:
            _pool.put(None)
            raise
        g.db, g.db_niveau = conn, 0
    return g.db


def liberer(_=None):
    if "db" in g:
        _pool.put(g.pop("db"))


@contextmanager
def tx():
    """Transaction : seul le niveau le plus externe valide ou annule."""
    conn = _connexion()
    g.db_niveau += 1
    try:
        with conn.cursor() as cur:
            yield cur
        if g.db_niveau == 1:
            conn.commit()
    except Exception:
        if g.db_niveau == 1:
            try:
                conn.rollback()
            except pymysql.Error:
                pass  # le ping de la prochaine requête rétablira la connexion
        raise
    finally:
        g.db_niveau -= 1


def query(sql, args=()):
    with tx() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def execute(sql, args=()):
    with tx() as cur:
        cur.execute(sql, args)
        return cur.lastrowid
