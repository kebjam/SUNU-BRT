"""Arrêts ordonnés d'une ligne."""
from flask import flash, redirect, render_template, request, url_for

from ..db import query, tx
from .audit import journaliser
from .regles import deplacer


def page():
    lignes = query("SELECT id_ligne, code_ligne, nom_ligne FROM LIGNE ORDER BY code_ligne")
    choix = request.args.get("ligne", type=int) or (lignes[0]["id_ligne"] if lignes else 0)
    arrets = query("SELECT a.id_station, s.nom_station FROM ARRET a JOIN STATION s USING (id_station) "
                   "WHERE a.id_ligne=%s ORDER BY a.ordre_station", (choix,))
    libres = query("SELECT id_station, nom_station FROM STATION WHERE id_station NOT IN "
                   "(SELECT id_station FROM ARRET WHERE id_ligne=%s) ORDER BY nom_station", (choix,))
    return render_template("arrets.html", titre="Arrêts", groupe="Réseau", lignes=lignes, choix=choix,
                           arrets=arrets, libres=libres)


def modifier():
    ligne = request.form.get("ligne", type=int)
    station = request.form.get("station", type=int)
    action = request.form.get("action")
    with tx() as cur:
        cur.execute("SELECT id_ligne FROM LIGNE WHERE id_ligne=%s FOR UPDATE", (ligne,))
        if not cur.fetchone():
            flash("Ligne introuvable.", "danger")
            return redirect(url_for("admin.arrets"))
        cur.execute("SELECT id_station FROM ARRET WHERE id_ligne=%s ORDER BY ordre_station", (ligne,))
        avant = [r["id_station"] for r in cur.fetchall()]
        cur.execute("SELECT COUNT(*) n FROM PASSAGE WHERE id_ligne=%s", (ligne,))
        a_des_passages = cur.fetchone()["n"] > 0
        if action == "ajouter" and station and station not in avant:
            cur.execute("INSERT INTO ARRET (id_ligne, ordre_station, id_station) "
                        "SELECT %s, COALESCE(MAX(ordre_station),0)+1, %s FROM ARRET WHERE id_ligne=%s",
                        (ligne, station, ligne))
            journaliser(cur, "CREATION", "ARRET", ligne, {"station": station})
        elif station in avant and a_des_passages:
            flash("Cette ligne a déjà des passages : ses arrêts ne peuvent plus être déplacés ni retirés.", "danger")
        elif station in avant:
            i = avant.index(station)
            if action == "retirer":
                apres = avant[:i] + avant[i + 1:]
            else:
                apres = deplacer(avant, i, -1 if action == "monter" else 1)
            cur.execute("DELETE FROM ARRET WHERE id_ligne=%s", (ligne,))
            if apres:
                cur.executemany("INSERT INTO ARRET (id_ligne, ordre_station, id_station) VALUES (%s,%s,%s)",
                                [(ligne, n, s) for n, s in enumerate(apres, 1)])
            journaliser(cur, "MODIFICATION", "ARRET", ligne, {"avant": avant, "après": apres})
    return redirect(url_for("admin.arrets", ligne=ligne))


ROUTES = [("/arrets", "arrets", page, ["GET"]), ("/arrets/modifier", "arrets_modifier", modifier, ["POST"])]
