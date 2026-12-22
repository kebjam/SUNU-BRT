"""Borne simulée et régularisation d'une entrée restée ouverte (ADMIN)."""
import pymysql
from flask import flash, redirect, render_template, request, url_for

from ..db import query, tx
from .audit import journaliser
from .titres import valider


def borne():
    if request.method == "POST":
        sid, station = request.form.get("support", type=int), request.form.get("station", type=int)
        action = request.form.get("action")
        try:
            with tx() as cur:
                if action == "regulariser":
                    motif = request.form.get("motif", "").strip()
                    if not motif:
                        raise ValueError("Le motif est obligatoire pour régulariser.")
                    vid = valider(cur, sid, station, "SORTIE")
                    journaliser(cur, "REGULARISATION", "VALIDATION", vid, {"motif": motif})
                elif action in ("ENTREE", "SORTIE"):
                    valider(cur, sid, station, action)
                else:
                    raise ValueError("Action inconnue.")
            flash(f"Support {sid} : {'régularisation' if action == 'regulariser' else action.lower()} enregistrée.", "success")
        except ValueError as e:
            flash(str(e), "danger")
        except pymysql.IntegrityError:
            flash("Station inconnue.", "danger")
        return redirect(url_for("admin.borne", support=sid, station=station))
    return render_template("borne.html", titre="Borne simulée", groupe="Billetterie",
                           stations=query("SELECT id_station, nom_station FROM STATION ORDER BY nom_station"))


ROUTES = [("/borne", "borne", borne, ["GET", "POST"])]
