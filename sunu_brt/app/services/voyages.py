"""Voyages : planification en 3 étapes, réaffectation, suppression."""
from datetime import datetime, timedelta

import pymysql
from flask import flash, redirect, render_template, request, url_for

from ..db import query, tx
from . import regles
from .audit import journaliser
from .export import en_csv
from .notifications import notifier

CRENEAUX = ("SELECT MIN(p.heure_passage_prevue) d, MAX(p.heure_passage_prevue) f FROM VOYAGE v "
            "JOIN PASSAGE p ON p.id_voyage=v.id_voyage WHERE v.{col}=%s AND v.id_voyage<>%s "
            "AND v.date_voyage BETWEEN %s AND %s GROUP BY v.id_voyage")


def jours(intervalle):
    """Dates de voyage pouvant chevaucher l'intervalle (passage de minuit compris)."""
    return intervalle[0].date() - timedelta(days=1), intervalle[1].date()


def creneaux(cur, col, valeur, sauf, intervalle):
    cur.execute(CRENEAUX.format(col=col), (valeur, sauf, *jours(intervalle)))
    return [(r["d"], r["f"]) for r in cur.fetchall()]


def verifier(cur, bus, conducteur, intervalle, sauf=0):
    """Verrouille le bus et le conducteur puis applique les règles 3 et 4."""
    cur.execute("SELECT statut FROM BUS WHERE id_bus=%s FOR UPDATE", (bus,))
    b = cur.fetchone()
    cur.execute("SELECT id_conducteur FROM CONDUCTEUR WHERE id_conducteur=%s FOR UPDATE", (conducteur,))
    if not b or not cur.fetchone():
        raise ValueError("Choisissez un bus et un conducteur.")
    erreur = regles.erreur_affectation(b["statut"], intervalle, creneaux(cur, "id_bus", bus, sauf, intervalle),
                                       creneaux(cur, "id_conducteur", conducteur, sauf, intervalle))
    if erreur:
        raise ValueError(erreur)


def disponibles(intervalle, sauf=0):
    with tx() as cur:
        cur.execute("SELECT v.id_bus, v.id_conducteur FROM VOYAGE v JOIN PASSAGE p ON p.id_voyage=v.id_voyage "
                    "WHERE v.id_voyage<>%s AND v.date_voyage BETWEEN %s AND %s "
                    "GROUP BY v.id_voyage, v.id_bus, v.id_conducteur "
                    "HAVING MIN(p.heure_passage_prevue) < %s AND MAX(p.heure_passage_prevue) > %s",
                    (sauf, *jours(intervalle), intervalle[1], intervalle[0]))
        pris = cur.fetchall()
        cur.execute("SELECT id_bus id, numero_parc nom FROM BUS WHERE statut='EN_SERVICE' ORDER BY numero_parc")
        bus = [b for b in cur.fetchall() if b["id"] not in {x["id_bus"] for x in pris}]
        cur.execute("SELECT id_conducteur id, CONCAT(prenom,' ',nom) nom FROM CONDUCTEUR ORDER BY nom")
        conducteurs = [c for c in cur.fetchall() if c["id"] not in {x["id_conducteur"] for x in pris}]
    return bus, conducteurs


def liste():
    voyages = query(
        "SELECT v.id_voyage, v.date_voyage, v.sens, b.numero_parc, CONCAT(c.prenom,' ',c.nom) conducteur, "
        "MIN(l.code_ligne) ligne, MIN(p.heure_passage_prevue) depart, MAX(p.heure_passage_prevue) fin "
        "FROM VOYAGE v JOIN BUS b ON b.id_bus=v.id_bus JOIN CONDUCTEUR c ON c.id_conducteur=v.id_conducteur "
        "LEFT JOIN PASSAGE p ON p.id_voyage=v.id_voyage LEFT JOIN LIGNE l ON l.id_ligne=p.id_ligne "
        "GROUP BY v.id_voyage, v.date_voyage, v.sens, b.numero_parc, conducteur ORDER BY depart DESC LIMIT 500")
    if "csv" in request.args:
        cols = ["id_voyage", "ligne", "sens", "depart", "fin", "numero_parc", "conducteur"]
        return en_csv("voyages", cols, [[r[c] for c in cols] for r in voyages])
    return render_template("voyages.html", titre="Voyages", groupe="Exploitation", voyages=voyages)


def planifier():
    f = request.values
    contexte = dict(titre="Planifier un voyage", groupe="Exploitation", f=f, etape=1,
                    lignes=query("SELECT id_ligne, code_ligne, nom_ligne, intervalle_min FROM LIGNE ORDER BY code_ligne"))
    ligne = next((x for x in contexte["lignes"] if x["id_ligne"] == f.get("ligne", type=int)), None)
    sens = f.get("sens")
    arrets = heures = None
    try:
        if not ligne or sens not in ("ALLER", "RETOUR"):
            return render_template("planifier.html", **contexte)
        depart = datetime.fromisoformat(f"{f.get('date')}T{f.get('heure')}")
        arrets = query("SELECT a.ordre_station, s.nom_station FROM ARRET a JOIN STATION s ON s.id_station=a.id_station "
                       f"WHERE a.id_ligne=%s ORDER BY a.ordre_station {'DESC' if sens == 'RETOUR' else 'ASC'}",
                       (ligne["id_ligne"],))
        if len(arrets) < 2:
            raise ValueError("Cette ligne a moins de 2 arrêts.")
        heures = [depart + timedelta(minutes=i * ligne["intervalle_min"]) for i in range(len(arrets))]
        if request.method == "POST":
            saisies = [datetime.fromisoformat(h) for h in request.form.getlist("prevue")]
            if len(saisies) == len(arrets):
                heures = saisies
            else:
                raise ValueError("Les arrêts de la ligne ont changé : recommencez.")
            passages = [(ligne["id_ligne"], a["ordre_station"], h) for a, h in zip(arrets, heures)]
            if erreur := regles.erreur_passages(passages, sens):
                raise ValueError(erreur)
            bus, conducteur = f.get("bus", type=int), f.get("conducteur", type=int)
            with tx() as cur:
                verifier(cur, bus, conducteur, (min(heures), max(heures)))
                cur.execute("INSERT INTO VOYAGE (date_voyage, sens, id_bus, id_conducteur) VALUES (%s,%s,%s,%s)",
                            (depart.date(), sens, bus, conducteur))
                vid = cur.lastrowid
                cur.executemany("INSERT INTO PASSAGE (id_voyage, id_ligne, ordre_station, heure_passage_prevue) "
                                "VALUES (%s,%s,%s,%s)", [(vid, *p) for p in passages])
                journaliser(cur, "CREATION", "VOYAGE", vid, {"bus": bus, "conducteur": conducteur})
                notifier(cur, f"Nouveau voyage n° {vid} le {depart:%d/%m à %H:%M}.", colonne="id_conducteur",
                         valeur=conducteur)
            flash("Voyage planifié.", "success")
            return redirect(url_for("admin.voyages"))
        bus, conducteurs = disponibles((heures[0], heures[-1]))
        contexte.update(etape=3 if f.get("bus") and f.get("conducteur") else 2, bus=bus, conducteurs=conducteurs,
                        passages=list(zip(arrets, heures)))
    except (ValueError, pymysql.IntegrityError) as e:
        flash(str(e) if isinstance(e, ValueError) else "Données refusées par la base.", "danger")
        # erreur à l'étape 3 : on la réaffiche avec les heures, le bus et le conducteur saisis
        if request.method == "POST" and arrets and heures:
            bus, conducteurs = disponibles((min(heures), max(heures)))
            contexte.update(etape=3, bus=bus, conducteurs=conducteurs, passages=list(zip(arrets, heures)))
    return render_template("planifier.html", **contexte)


def fiche(vid):
    passages = query("SELECT p.heure_passage_prevue prevue, p.heure_passage_reelle reelle, s.nom_station "
                     "FROM PASSAGE p JOIN ARRET a ON a.id_ligne=p.id_ligne AND a.ordre_station=p.ordre_station "
                     "JOIN STATION s ON s.id_station=a.id_station WHERE p.id_voyage=%s ORDER BY prevue", (vid,))
    voyage = query("SELECT * FROM VOYAGE WHERE id_voyage=%s", (vid,))
    if not voyage or not passages:
        flash("Voyage introuvable.", "danger")
        return redirect(url_for("admin.voyages"))
    bus, conducteurs = disponibles((passages[0]["prevue"], passages[-1]["prevue"]), vid)
    return render_template("voyage.html", titre=f"Voyage n° {vid}", groupe="Exploitation", v=voyage[0],
                           passages=passages, bus=bus, conducteurs=conducteurs, retard=regles.retard_min)


def agir(vid):
    try:
        with tx() as cur:
            cur.execute("SELECT id_conducteur FROM VOYAGE WHERE id_voyage=%s FOR UPDATE", (vid,))
            actuel = cur.fetchone()
            if not actuel:
                raise ValueError("Voyage introuvable.")
            ancien = actuel["id_conducteur"]
            if request.form.get("action") == "supprimer":
                cur.execute("SELECT (SELECT COUNT(*) FROM INCIDENT WHERE id_voyage=%s) + "
                            "(SELECT COUNT(*) FROM CONTROLE WHERE id_voyage=%s) n", (vid, vid))
                if cur.fetchone()["n"]:
                    raise ValueError("Suppression impossible : ce voyage a des incidents ou des contrôles.")
                cur.execute("DELETE FROM VOYAGE WHERE id_voyage=%s", (vid,))
                journaliser(cur, "SUPPRESSION", "VOYAGE", vid)
                notifier(cur, f"Le voyage n° {vid} est annulé.", colonne="id_conducteur", valeur=ancien)
            else:
                bus, conducteur = request.form.get("bus", type=int), request.form.get("conducteur", type=int)
                cur.execute("SELECT MIN(heure_passage_prevue) d, MAX(heure_passage_prevue) f FROM PASSAGE "
                            "WHERE id_voyage=%s", (vid,))
                r = cur.fetchone()
                verifier(cur, bus, conducteur, (r["d"], r["f"]), vid)
                cur.execute("UPDATE VOYAGE SET id_bus=%s, id_conducteur=%s WHERE id_voyage=%s", (bus, conducteur, vid))
                journaliser(cur, "MODIFICATION", "VOYAGE", vid, {"bus": bus, "conducteur": conducteur})
                notifier(cur, f"Le voyage n° {vid} vous est affecté ou a été modifié.", colonne="id_conducteur",
                         valeur=conducteur)
                if ancien != conducteur:
                    notifier(cur, f"Le voyage n° {vid} ne vous est plus affecté.", colonne="id_conducteur", valeur=ancien)
        flash("Enregistré.", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("admin.voyages"))


ROUTES = [("/voyages", "voyages", liste, ["GET"]),
          ("/voyages/planifier", "planifier", planifier, ["GET", "POST"]),
          ("/voyages/<int:vid>", "voyage", fiche, ["GET"]),
          ("/voyages/<int:vid>/agir", "voyage_agir", agir, ["POST"])]
