"""Suivi des incidents (ADMIN)."""
from flask import flash, redirect, render_template, request, url_for

from ..db import query, tx
from .audit import journaliser
from .export import en_csv

GRAVITES = ["BASSE", "MOYENNE", "HAUTE", "CRITIQUE"]
STATUTS = ["OUVERT", "EN_COURS", "RESOLU", "CLOS"]


def page():
    rows = query("SELECT i.*, u.login FROM INCIDENT i JOIN UTILISATEUR u ON u.id_utilisateur=i.id_utilisateur "
                 "ORDER BY i.horodatage DESC LIMIT 500")
    if "csv" in request.args:
        cols = ["horodatage", "id_voyage", "gravite", "statut", "description", "login"]
        return en_csv("incidents", cols, [[r[c] for c in cols] for r in rows])
    return render_template("incidents.html", titre="Incidents", groupe="Exploitation", rows=rows, statuts=STATUTS)


def statut():
    iid, valeur = request.form.get("id", type=int), request.form.get("statut")
    if valeur in STATUTS:
        with tx() as cur:
            cur.execute("UPDATE INCIDENT SET statut=%s WHERE id_incident=%s", (valeur, iid))
            journaliser(cur, "MODIFICATION", "INCIDENT", iid, {"statut": valeur})
        flash("Statut mis à jour.", "success")
    return redirect(url_for("admin.incidents"))


ROUTES = [("/incidents", "incidents", page, ["GET"]), ("/incidents/statut", "incident_statut", statut, ["POST"])]
