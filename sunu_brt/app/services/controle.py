"""Vérification de titre et contrôles. Le contrôleur vient du compte (règle 10)."""
from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..db import query, tx
from . import regles, titres
from .audit import journaliser


def _contexte(titre):
    choix = []
    if current_user.role == "ADMIN":
        choix = query("SELECT id_controleur id, CONCAT(prenom,' ',nom) nom FROM CONTROLEUR ORDER BY nom")
    saisie = request.values.get("controleur", type=int) or (choix[0]["id"] if choix else 0)
    cid = regles.controleur_du_controle(current_user.role, current_user.id_controleur, saisie)
    return cid, dict(titre=titre, groupe="Contrôle", choix=choix, cid=cid)


def _resultat(cur, sid):
    """sid None : aucun support présenté."""
    if sid is not None:
        cur.execute("SELECT id_support FROM SUPPORT WHERE id_support=%s FOR UPDATE", (sid,))
        if not cur.fetchone():
            raise ValueError("Support inconnu.")
    instant, achats, vals = titres.charger(cur, [] if sid is None else [sid])
    return regles.resultat_controle(sid is not None, achats.get(sid, []), vals.get(sid, []), instant)


def _voyages_en_cours(cur=None):
    """Avec cur : réutilise la connexion de la transaction en cours."""
    sql = ("SELECT v.id_voyage, b.numero_parc, v.sens FROM VOYAGE v JOIN BUS b ON b.id_bus=v.id_bus "
                 "JOIN PASSAGE p ON p.id_voyage=v.id_voyage "
           "WHERE v.date_voyage >= CURDATE() - INTERVAL 1 DAY GROUP BY v.id_voyage, b.numero_parc, v.sens "
                 "HAVING NOW() BETWEEN MIN(p.heure_passage_prevue) - INTERVAL 30 MINUTE "
                 "AND MAX(p.heure_passage_prevue) + INTERVAL 60 MINUTE ORDER BY v.id_voyage")
    if cur is None:
        return query(sql)
    cur.execute(sql)
    return cur.fetchall()


def _page(vue, titre):
    cid, c = _contexte(titre)
    sid = request.values.get("support", type=int)
    bareme = current_app.config["BAREME"]
    if request.method == "POST":
        try:
            with tx() as cur:
                resultat = _resultat(cur, sid)
                if resultat != request.form.get("attendu"):
                    raise ValueError("La situation du titre a changé : vérifiez à nouveau.")
                voyage = request.form.get("voyage", type=int)
                if voyage not in [v["id_voyage"] for v in _voyages_en_cours(cur)]:
                    raise ValueError("Choisissez un voyage en cours.")
                amende = None
                if resultat != "CONFORME":
                    amende = request.form.get("amende", type=int)
                    if not amende or amende <= 0:
                        raise ValueError("Le montant de l’amende doit être supérieur à 0.")
                cur.execute("INSERT INTO CONTROLE (horodatage_controle, resultat, montant_amende_fcfa, id_controleur, "
                            "id_voyage, id_support) VALUES (NOW(),%s,%s,%s,%s,%s)", (resultat, amende, cid, voyage, sid))
                trace = {"par ADMIN pour le compte du contrôleur": cid} if current_user.role == "ADMIN" else None
                journaliser(cur, "CREATION", "CONTROLE", cur.lastrowid, trace)
            flash("Contrôle enregistré.", "success")
        except ValueError as e:
            flash(str(e), "danger")
        return redirect(url_for(f"controleur.{vue}", controleur=cid))
    resultat = None
    if sid is not None or request.args.get("sans"):
        try:
            with tx() as cur:
                resultat = _resultat(cur, None if request.args.get("sans") else sid)
        except ValueError as e:
            flash(str(e), "danger")
    return render_template("controle.html", vue=vue, resultat=resultat, sid=None if request.args.get("sans") else sid,
                           amende=bareme.get(resultat), voyages=_voyages_en_cours() if resultat else [], **c)


def verifier():
    return _page("verifier", "Vérifier un titre")


def nouveau():
    return _page("nouveau", "Nouveau contrôle")


def historique():
    cid, c = _contexte("Mes contrôles")
    rows = query("SELECT horodatage_controle h, resultat, montant_amende_fcfa amende, id_voyage, id_support "
                 "FROM CONTROLE WHERE id_controleur=%s ORDER BY h DESC LIMIT 200", (cid,))
    return render_template("controle.html", vue="historique", rows=rows, **c)


ROUTES = [("/verifier", "verifier", verifier, ["GET", "POST"]), ("/nouveau", "nouveau", nouveau, ["GET", "POST"]),
          ("/historique", "historique", historique, ["GET"])]
