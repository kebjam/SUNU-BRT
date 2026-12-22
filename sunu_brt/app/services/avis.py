"""Avis des clients : liés à un trajet réel (une validation d'entrée sur leur support)."""
from types import SimpleNamespace

import pymysql
from flask import abort, flash, redirect, render_template, request, url_for

from ..db import query, tx
from . import regles
from .audit import journaliser
from .client import _contexte, _trace
from .export import en_csv
from .notifications import notifier

LISTE = ("SELECT a.horodatage, a.note, a.critere, a.commentaire, v.horodatage_validation trajet, s.nom_station "
         "FROM AVIS a JOIN VALIDATION v ON v.id_validation=a.id_validation "
         "JOIN STATION s ON s.id_station=v.id_station ")


def _absente(e):
    if e.args[0] != 1146:
        raise e
    flash("Les avis ne sont pas encore activés : importez migrations/v12.sql.", "warning")


def donner():
    uid, c = _contexte("Donner mon avis")
    c["groupe"] = "Espace client"
    if request.method == "POST":
        vid, note = request.form.get("trajet", type=int), request.form.get("note", type=int)
        critere, texte = request.form.get("critere"), request.form.get("commentaire", "").strip()
        try:
            if erreur := regles.erreur_avis(note, critere, texte):
                raise ValueError(erreur)
            with tx() as cur:
                cur.execute("SELECT 1 FROM VALIDATION v JOIN SUPPORT s ON s.id_support=v.id_support "
                            "WHERE v.id_validation=%s AND v.type_validation='ENTREE' AND s.id_usager=%s", (vid, uid))
                if not cur.fetchone():
                    abort(403)
                cur.execute("INSERT INTO AVIS (note, critere, commentaire, id_validation) VALUES (%s,%s,%s,%s)",
                            (note, critere, texte or None, vid))
                journaliser(cur, "CREATION", "AVIS", cur.lastrowid, _trace(uid))
                notifier(cur, f"Nouvel avis : {regles.CRITERES[critere]}, {note}/5.", role="ADMIN")
            flash("Merci, votre avis est enregistré.", "success")
        except ValueError as e:
            flash(str(e), "danger")
        except pymysql.IntegrityError:
            flash("Vous avez déjà donné un avis sur ce critère pour ce trajet.", "danger")
        except pymysql.err.ProgrammingError as e:
            _absente(e)
        return redirect(url_for("client.avis", usager=uid))
    trajets = query("SELECT v.id_validation id, v.horodatage_validation h, t.nom_station FROM VALIDATION v "
                    "JOIN SUPPORT s ON s.id_support=v.id_support JOIN STATION t ON t.id_station=v.id_station "
                    "WHERE s.id_usager=%s AND v.type_validation='ENTREE' ORDER BY h DESC LIMIT 50", (uid,))
    try:
        rows = query(LISTE + "JOIN SUPPORT p ON p.id_support=v.id_support WHERE p.id_usager=%s "
                             "ORDER BY a.horodatage DESC LIMIT 100", (uid,))
    except pymysql.err.ProgrammingError as e:
        _absente(e)
        rows = []
    return render_template("avis.html", formulaire=True, trajets=trajets, rows=rows, criteres=regles.CRITERES, **c)


def consulter():
    try:
        export = "csv" in request.args
        rows = query(LISTE + "ORDER BY a.horodatage DESC" + ("" if export else " LIMIT 200"))
        moyennes = {m["critere"]: m for m in query("SELECT critere, ROUND(AVG(note),1) moyenne, COUNT(*) n "
                                                   "FROM AVIS GROUP BY critere")}
    except pymysql.err.ProgrammingError as e:
        _absente(e)
        export, rows, moyennes = False, [], {}
    if export:
        cols = ["horodatage", "critere", "note", "commentaire", "trajet", "nom_station"]
        return en_csv("avis", cols, [[r[k] for k in cols] for r in rows])
    return render_template("avis.html", formulaire=False, rows=rows, moyennes=moyennes, criteres=regles.CRITERES,
                           titre="Avis clients", groupe="Exploitation")


ROUTES = [("/avis", "avis", donner, ["GET", "POST"])]
ADMIN = SimpleNamespace(ROUTES=[("/avis", "avis", consulter, ["GET"])])
