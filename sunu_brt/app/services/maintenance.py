"""Flotte et interventions (agent de maintenance et ADMIN)."""
from datetime import datetime
from types import SimpleNamespace

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..db import query, tx
from . import regles
from .audit import journaliser
from .export import en_csv
from .notifications import notifier

TYPES = ["PREVENTIVE", "CORRECTIVE"]


def flotte():
    bus = query("SELECT b.id_bus, b.numero_parc, b.immatriculation, b.statut, m.constructeur, m.libelle_modele "
                "FROM BUS b JOIN MODELE_BUS m ON m.id_modele=b.id_modele ORDER BY b.numero_parc")
    return render_template("maintenance.html", vue="flotte", titre="Flotte", groupe="Maintenance", bus=bus)


def statut():
    bid = request.form.get("id", type=int)
    with tx() as cur:
        cur.execute("SELECT statut FROM BUS WHERE id_bus=%s FOR UPDATE", (bid,))
        b = cur.fetchone()
        cur.execute("SELECT COUNT(*) n FROM INTERVENTION WHERE id_bus=%s AND date_debut<=NOW() "
                    "AND (date_fin IS NULL OR date_fin>NOW())", (bid,))
        ouverte = cur.fetchone()["n"]
        if not b or b["statut"] == "HORS_SERVICE":
            flash("Seul un administrateur peut modifier un bus hors service.", "danger")
        elif b["statut"] == "EN_MAINTENANCE" and ouverte:
            flash("Clôturez d’abord l’intervention en cours.", "danger")
        else:
            nouveau = "EN_SERVICE" if b["statut"] == "EN_MAINTENANCE" else "EN_MAINTENANCE"
            cur.execute("UPDATE BUS SET statut=%s WHERE id_bus=%s", (nouveau, bid))
            journaliser(cur, "MODIFICATION", "BUS", bid, {"avant": b["statut"], "après": nouveau})
            flash("Statut mis à jour.", "success")
    return redirect(url_for(".flotte"))


def interventions():
    if "csv" in request.args:
        cols = ["numero_parc", "type_intervention", "date_debut", "date_fin", "cout_fcfa", "description"]
        rows = query("SELECT i.*, b.numero_parc FROM INTERVENTION i JOIN BUS b ON b.id_bus=i.id_bus ORDER BY i.date_debut DESC")
        return en_csv("interventions", cols, [[r[c] for c in cols] for r in rows])
    return render_template(
        "maintenance.html", vue="interventions", titre="Interventions", groupe="Maintenance", types=TYPES,
        rows=query("SELECT i.*, b.numero_parc FROM INTERVENTION i JOIN BUS b ON b.id_bus=i.id_bus "
                   "ORDER BY i.date_debut DESC LIMIT 200"),
        bus=query("SELECT id_bus, numero_parc FROM BUS ORDER BY numero_parc"),
        modif=next(iter(query("SELECT * FROM INTERVENTION WHERE id_intervention=%s",
                              (request.args.get("id", type=int),))), None))


def enregistrer():
    f = request.form
    iid = f.get("id", type=int)
    try:
        debut = datetime.fromisoformat(f.get("date_debut", ""))
        fin = datetime.fromisoformat(f["date_fin"]) if f.get("date_fin") else None
        bus, type_, cout = f.get("bus", type=int), f.get("type"), f.get("cout", 0, type=int)
        if type_ not in TYPES or cout < 0:
            raise ValueError
    except ValueError:
        flash("Vérifiez les dates, le type et le coût.", "danger")
        return redirect(url_for(".interventions", id=iid))
    try:
        with tx() as cur:
            cur.execute("SELECT id_bus FROM BUS WHERE id_bus=%s FOR UPDATE", (bus,))
            if not cur.fetchone():
                raise ValueError("Bus inconnu.")
            avant = None
            if iid:
                cur.execute("SELECT * FROM INTERVENTION WHERE id_intervention=%s FOR UPDATE", (iid,))
                avant = cur.fetchone()
                if not avant:
                    raise ValueError("Intervention introuvable.")
            cur.execute("SELECT date_debut d, date_fin f FROM INTERVENTION WHERE id_bus=%s AND id_intervention<>%s",
                        (bus, iid or 0))
            if erreur := regles.erreur_intervention(debut, fin, [(r["d"], r["f"]) for r in cur.fetchall()]):
                raise ValueError(erreur)
            nouvelle = not avant or avant["id_bus"] != bus or avant["type_intervention"] != type_
            if type_ == "PREVENTIVE" and nouvelle:
                cur.execute("SELECT COUNT(*) n FROM VOYAGE v JOIN PASSAGE p ON p.id_voyage=v.id_voyage "
                            "WHERE v.id_bus=%s AND p.heure_passage_prevue>NOW()", (bus,))
                if cur.fetchone()["n"]:
                    raise ValueError("Intervention préventive refusée : ce bus a encore des voyages à venir.")
            valeurs = (type_, debut, fin, cout, f.get("description", "").strip()[:2000], bus)
            if iid:
                cur.execute("UPDATE INTERVENTION SET type_intervention=%s, date_debut=%s, date_fin=%s, cout_fcfa=%s, "
                            "description=%s, id_bus=%s WHERE id_intervention=%s", (*valeurs, iid))
            else:
                agent = current_user.id_agent if current_user.role != "ADMIN" else None
                cur.execute("INSERT INTO INTERVENTION (type_intervention, date_debut, date_fin, cout_fcfa, description, "
                            "id_bus, id_agent) VALUES (%s,%s,%s,%s,%s,%s,%s)", (*valeurs, agent))
            cible = iid or cur.lastrowid
            if not iid and (fin is None or fin > datetime.now()):
                notifier(cur, f"Intervention {type_.lower()} ouverte à partir du {debut:%d/%m à %H:%M}.",
                         role="AGENT_MAINTENANCE")
            cur.execute("UPDATE BUS SET statut='EN_MAINTENANCE' WHERE id_bus=%s AND statut='EN_SERVICE' "
                        "AND (%s IS NULL OR %s > NOW()) AND %s <= NOW()", (bus, fin, fin, debut))
            journaliser(cur, "MODIFICATION" if iid else "CREATION", "INTERVENTION", cible,
                        {"avant": avant, "après": valeurs})
        flash("Intervention enregistrée.", "success")
    except ValueError as e:
        flash(str(e), "danger")
        return redirect(url_for(".interventions", id=iid))
    return redirect(url_for(".interventions"))


def supprimer():
    if current_user.role != "ADMIN":
        abort(403)
    iid = request.form.get("id", type=int)
    with tx() as cur:
        cur.execute("DELETE FROM INTERVENTION WHERE id_intervention=%s", (iid,))
        journaliser(cur, "SUPPRESSION", "INTERVENTION", iid)
    flash("Supprimé.", "success")
    return redirect(url_for(".interventions"))


_INTERVENTIONS = [("/interventions", "interventions", interventions, ["GET"]),
                  ("/interventions/enregistrer", "intervention_enregistrer", enregistrer, ["POST"]),
                  ("/interventions/supprimer", "intervention_supprimer", supprimer, ["POST"])]
ADMIN = SimpleNamespace(ROUTES=_INTERVENTIONS)
ROUTES = [("/flotte", "flotte", flotte, ["GET"]), ("/flotte/statut", "statut", statut, ["POST"]), *_INTERVENTIONS]
