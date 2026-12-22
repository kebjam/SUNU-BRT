"""Espace client : tout est filtré par l'usager lié au compte. L'ADMIN peut agir pour lui (tracé)."""
import pymysql
from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..db import query, tx
from . import regles, titres
from .audit import journaliser

TYPES_SUPPORT = ["BSC", "CSC", "M_TICKET"]
MOYENS = {"CLIENT": ["MOBILE_MONEY", "CARTE_BANCAIRE"], "ADMIN": ["ESPECES", "MOBILE_MONEY", "CARTE_BANCAIRE"]}


def _contexte(titre):
    choix = []
    if current_user.role == "ADMIN":
        choix = query("SELECT id_usager id, CONCAT(prenom,' ',nom) nom FROM USAGER ORDER BY nom")
        choix.append({"id": 0, "nom": "Supports anonymes"})
        uid = request.values.get("usager", choix[0]["id"], type=int)
    else:
        uid = current_user.id_usager
    return uid, dict(titre=titre, groupe="Espace client", choix=choix, uid=uid)


def _trace(uid):
    return {"par ADMIN pour le compte de l'usager": uid} if current_user.role == "ADMIN" else None


def _supports(uid):
    # <=> : égalité qui accepte NULL (supports anonymes, réservés à l'ADMIN)
    with tx() as cur:
        cur.execute("SELECT id_support, type_support, date_emission FROM SUPPORT WHERE id_usager <=> %s "
                    "ORDER BY id_support", (uid or None,))
        liste = cur.fetchall()
        etats = titres.etats(cur, [s["id_support"] for s in liste])
        for s in liste:
            instant, titre, dernier = etats[s["id_support"]]
            s["ouvert"] = dernier == "ENTREE"
            if titre:
                s.update(produit=titre[0]["libelle"], restants=titre[2],
                         minutes=int((titre[1] - instant).total_seconds() // 60))
    return liste


def _historique(uid, limite):
    achats = query("SELECT a.horodatage_achat h, a.id_support, p.libelle, a.montant_fcfa FROM ACHAT a "
                   "JOIN SUPPORT s ON s.id_support=a.id_support JOIN PRODUIT_TARIFAIRE p ON p.id_produit=a.id_produit "
                   f"WHERE s.id_usager <=> %s ORDER BY h DESC LIMIT {int(limite)}", (uid or None,))
    validations = query("SELECT v.horodatage_validation h, v.id_support, v.type_validation, t.nom_station "
                        "FROM VALIDATION v JOIN SUPPORT s ON s.id_support=v.id_support "
                        "JOIN STATION t ON t.id_station=v.id_station "
                        f"WHERE s.id_usager <=> %s ORDER BY h DESC LIMIT {int(limite)}", (uid or None,))
    return achats, validations


def mon_espace():
    uid, c = _contexte("Mon espace")
    if request.method == "POST" and uid:
        tel = regles.normaliser("telephone", request.form.get("telephone", ""))
        if erreur := regles.erreur_format("USAGER", "telephone", tel):
            flash(erreur, "danger")
        else:
            with tx() as cur:
                cur.execute("UPDATE USAGER SET telephone=%s WHERE id_usager=%s", (tel, uid))
                journaliser(cur, "MODIFICATION", "USAGER", uid, {"telephone": tel, **(_trace(uid) or {})})
            flash("Téléphone mis à jour.", "success")
        return redirect(url_for("client.mon-espace", usager=uid))
    usager = query("SELECT * FROM USAGER WHERE id_usager=%s", (uid,))
    achats, validations = _historique(uid, 5)
    return render_template("client.html", vue="espace", usager=usager[0] if usager else None,
                           supports=_supports(uid), achats=achats, validations=validations, **c)


def supports():
    uid, c = _contexte("Mes supports")
    if request.method == "POST":
        type_ = request.form.get("type")
        try:
            with tx() as cur:
                if uid:
                    cur.execute("SELECT id_usager FROM USAGER WHERE id_usager=%s FOR UPDATE", (uid,))
                    if not cur.fetchone():
                        abort(404)
                    cur.execute("SELECT COUNT(*) n FROM SUPPORT WHERE id_usager=%s", (uid,))
                    if erreur := regles.erreur_limite_supports(cur.fetchone()["n"]):
                        raise ValueError(erreur)
                if type_ not in TYPES_SUPPORT:
                    raise ValueError("Type de support inconnu.")
                cur.execute("INSERT INTO SUPPORT (type_support, date_emission, id_usager) VALUES (%s, CURDATE(), %s)",
                            (type_, uid or None))
                journaliser(cur, "CREATION", "SUPPORT", cur.lastrowid, _trace(uid))
            flash("Support émis.", "success")
        except ValueError as e:
            flash(str(e), "danger")
        return redirect(url_for("client.supports", usager=uid))
    return render_template("client.html", vue="supports", supports=_supports(uid), types=TYPES_SUPPORT, **c)


def acheter():
    uid, c = _contexte("Acheter un titre")
    admin = current_user.role == "ADMIN"
    moyens = MOYENS["ADMIN" if admin else "CLIENT"]
    if request.method == "POST":
        try:
            if not request.form.get("_jeton"):
                raise ValueError("Formulaire incomplet : rechargez la page.")
            moyen = request.form.get("moyen")
            if moyen not in moyens:
                raise ValueError("Moyen de paiement non autorisé.")
            with tx() as cur:
                support = titres.verrouiller(cur, request.form.get("support", type=int))
                if (support["id_usager"] or 0) != uid:
                    abort(403)
                titres.vendre(cur, support, request.form.get("produit", type=int),
                              "GUICHET" if admin else "SITE_WEB", moyen, _trace(uid))
            flash("Achat enregistré (paiement simulé).", "success")
            return redirect(url_for("client.supports", usager=uid))
        except (ValueError, pymysql.IntegrityError) as e:
            flash(str(e) if isinstance(e, ValueError) else "Achat refusé.", "danger")
            return redirect(url_for("client.acheter", usager=uid))
    return render_template("client.html", vue="acheter", moyens=moyens,
                           supports=query("SELECT id_support, type_support FROM SUPPORT WHERE id_usager <=> %s",
                                          (uid or None,)),
                           produits=query("SELECT * FROM PRODUIT_TARIFAIRE ORDER BY prix_fcfa"), **c)


def historique():
    uid, c = _contexte("Historique")
    achats, validations = _historique(uid, 200)
    return render_template("client.html", vue="historique", achats=achats, validations=validations, **c)


ROUTES = [("/mon-espace", "mon-espace", mon_espace, ["GET", "POST"]), ("/supports", "supports", supports, ["GET", "POST"]),
          ("/acheter", "acheter", acheter, ["GET", "POST"]), ("/historique", "historique", historique, ["GET"])]
