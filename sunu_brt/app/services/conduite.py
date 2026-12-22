"""Espace conducteur. L'ADMIN peut agir pour le compte d'un conducteur (tracé)."""
from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..db import query, tx
from . import regles
from .audit import journaliser
from .incidents import GRAVITES
from .notifications import notifier

DU_JOUR = ("v.id_conducteur=%s AND (v.date_voyage=CURDATE() OR EXISTS (SELECT 1 FROM PASSAGE x "
           "WHERE x.id_voyage=v.id_voyage AND x.heure_passage_prevue >= CURDATE() "
           "AND x.heure_passage_prevue < CURDATE() + INTERVAL 1 DAY))")


def _contexte(titre):
    choix = []
    if current_user.role == "ADMIN":
        choix = query("SELECT id_conducteur id, CONCAT(prenom,' ',nom) nom FROM CONDUCTEUR ORDER BY nom")
        cid = request.values.get("conducteur", type=int) or (choix[0]["id"] if choix else 0)
    else:
        cid = current_user.id_conducteur
    return cid, dict(titre=titre, groupe="Conduite", choix=choix, cid=cid)


def _voyages(cid):
    return query("SELECT v.id_voyage, v.sens, b.numero_parc, b.immatriculation, b.statut, m.constructeur, "
                 "m.libelle_modele, m.capacite_places FROM VOYAGE v JOIN BUS b ON b.id_bus=v.id_bus "
                 f"JOIN MODELE_BUS m ON m.id_modele=b.id_modele WHERE {DU_JOUR} ORDER BY v.id_voyage", (cid,))


def _trace(details=None):
    if current_user.role == "ADMIN":
        return {"par ADMIN pour le compte du conducteur": request.values.get("conducteur"), **(details or {})}
    return details


def voyages():
    cid, c = _contexte("Mes voyages du jour")
    liste = _voyages(cid)
    passages = query(
        "SELECT p.id_voyage, p.ordre_station, p.heure_passage_prevue prevue, p.heure_passage_reelle reelle, "
        "s.nom_station FROM PASSAGE p JOIN ARRET a ON a.id_ligne=p.id_ligne AND a.ordre_station=p.ordre_station "
        "JOIN STATION s ON s.id_station=a.id_station WHERE p.id_voyage IN "
        f"({','.join(['%s'] * len(liste))}) ORDER BY prevue", [v["id_voyage"] for v in liste]) if liste else []
    for v in liste:
        v["passages"] = [p for p in passages if p["id_voyage"] == v["id_voyage"]]
        v["suivant"] = next((p["ordre_station"] for p in v["passages"] if not p["reelle"]), None)
    return render_template("conduite.html", vue="voyages", voyages=liste, retard=regles.retard_min, **c)


def arrivee():
    cid, _ = _contexte("")
    vid = request.form.get("voyage", type=int)
    with tx() as cur:
        cur.execute(f"SELECT v.id_voyage FROM VOYAGE v WHERE v.id_voyage=%s AND {DU_JOUR} FOR UPDATE", (vid, cid))
        if not cur.fetchone():
            abort(403)
        cur.execute("SELECT ordre_station FROM PASSAGE WHERE id_voyage=%s AND heure_passage_reelle IS NULL "
                    "ORDER BY heure_passage_prevue LIMIT 1", (vid,))
        p = cur.fetchone()
        if p and p["ordre_station"] == request.form.get("ordre", type=int):
            cur.execute("UPDATE PASSAGE SET heure_passage_reelle=NOW() WHERE id_voyage=%s AND ordre_station=%s",
                        (vid, p["ordre_station"]))
            journaliser(cur, "ARRIVEE", "PASSAGE", vid, _trace({"ordre": p["ordre_station"]}))
            flash("Arrivée enregistrée.", "success")
    return redirect(url_for("conducteur.voyages", conducteur=cid))


def bus():
    cid, c = _contexte("Mon bus")
    return render_template("conduite.html", vue="bus", voyages=_voyages(cid), **c)


def incident():
    cid, c = _contexte("Signaler un incident")
    liste = _voyages(cid)
    if request.method == "POST":
        vid = request.form.get("voyage", type=int)
        texte, gravite = request.form.get("description", "").strip(), request.form.get("gravite")
        if vid not in [v["id_voyage"] for v in liste] or not texte or gravite not in GRAVITES:
            flash("Choisissez un de vos voyages du jour, une gravité et décrivez l’incident.", "danger")
        else:
            with tx() as cur:
                cur.execute("INSERT INTO INCIDENT (horodatage, description, gravite, id_voyage, id_utilisateur) "
                            "VALUES (NOW(),%s,%s,%s,%s)", (texte[:2000], gravite, vid, current_user.id_utilisateur))
                journaliser(cur, "CREATION", "INCIDENT", cur.lastrowid, _trace())
                notifier(cur, f"Incident signalé (gravité {gravite.lower()}) sur le voyage {vid}.", role="ADMIN")
            flash("Incident signalé.", "success")
        return redirect(url_for("conducteur.incident", conducteur=cid))
    return render_template("conduite.html", vue="incident", voyages=liste, gravites=GRAVITES, **c)


ROUTES = [("/voyages", "voyages", voyages, ["GET"]), ("/arrivee", "arrivee", arrivee, ["POST"]),
          ("/bus", "bus", bus, ["GET"]), ("/incident", "incident", incident, ["GET", "POST"])]
