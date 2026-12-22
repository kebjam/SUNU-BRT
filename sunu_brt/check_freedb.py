"""Rapport de compatibilité FreeDB (crée puis supprime des objets chk_*)."""
import pymysql

from app.config import Config
from app.db import connect

conn = connect(Config.DB)
cur = conn.cursor()


def test(nom, ordres, doit_echouer=None):
    try:
        for o in ordres:
            cur.execute(o)
        if doit_echouer:
            try:
                cur.execute(doit_echouer)
                print(f"{nom} : NON appliqué")
                return
            except pymysql.Error:
                pass
        print(f"{nom} : OK")
    except pymysql.Error as e:
        print(f"{nom} : ÉCHEC {e}")


cur.execute("SELECT VERSION() v")
print("Version :", cur.fetchone()["v"])
try:
    test("InnoDB", ["CREATE TABLE chk_p (id INT PRIMARY KEY) ENGINE=InnoDB"])
    test("Clés étrangères", ["CREATE TABLE chk_f (id INT, FOREIGN KEY (id) REFERENCES chk_p(id)) ENGINE=InnoDB"],
         "INSERT INTO chk_f VALUES (99)")
    test("CHECK", ["CREATE TABLE chk_c (n INT, CHECK (n > 0))"], "INSERT INTO chk_c VALUES (-1)")
    test("Trigger", ["CREATE TRIGGER chk_t BEFORE INSERT ON chk_p FOR EACH ROW SET NEW.id = NEW.id"])
finally:
    for t in ("chk_f", "chk_c", "chk_p"):
        cur.execute(f"DROP TABLE IF EXISTS {t}")
    conn.close()
