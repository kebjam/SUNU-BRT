"""Notifications : chacun ne lit et ne modifie que les siennes."""
import time

import pymysql
from flask import Blueprint, current_app, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from ..db import execute, query, tx
from . import regles

bp = Blueprint("notifications", __name__, url_prefix="/notifications")
COLONNES = {"id_conducteur", "id_usager"}


def _absente(e):
    """Table non créée : l'application continue de fonctionner."""
    if e.args[0] != 1146:
        raise e
    current_app.logger.warning("Table NOTIFICATION absente : importez migrations/v11.sql")


def notifier(cur, message, role=None, colonne=None, valeur=None, cle=None):
    """Destinataires : les comptes actifs d'un rôle, ou ceux liés à une personne."""
    if colonne:
        if colonne not in COLONNES or valeur is None:
            return
        filtre, arg = f"{colonne}=%s", valeur
    else:
        filtre, arg = "role=%s", role
    try:
        cur.execute("INSERT IGNORE INTO NOTIFICATION (id_utilisateur, message, cle) "
                    f"SELECT id_utilisateur, %s, %s FROM UTILISATEUR WHERE actif=1 AND {filtre}",
                    (message[:255], cle, arg))
    except pymysql.err.ProgrammingError as e:
        _absente(e)


def _expirations():
    """Sans tâche planifiée : vérification à la visite du client, au plus toutes les 5 minutes."""
    if time.time() - session.get("expirations", 0) < 300:
        return
    session["expirations"] = time.time()
    from . import titres  # import tardif : titres importe ce module
    with tx() as cur:
        cur.execute("SELECT id_support FROM SUPPORT WHERE id_usager=%s", (current_user.id_usager,))
        for sid, (instant, titre, _) in titres.etats(cur, [r["id_support"] for r in cur.fetchall()]).items():
            if titre and regles.bientot_expire(titre[1] - instant, titre[0]["duree_validite_min"]):
                notifier(cur, f"Support n° {sid} : « {titre[0]['libelle']} » expire le {titre[1]:%d/%m à %H:%M}.",
                         colonne="id_usager", valeur=current_user.id_usager, cle=f"exp:{sid}:{titre[1]:%y%m%d%H%M}")


def non_lues():
    try:
        if current_user.role == "CLIENT":
            _expirations()
        return query("SELECT COUNT(*) n FROM NOTIFICATION WHERE id_utilisateur=%s AND lue=0",
                     (current_user.id_utilisateur,))[0]["n"]
    except pymysql.err.ProgrammingError as e:
        _absente(e)
        return 0


@bp.get("/")
@login_required
def page():
    try:
        rows = query("SELECT * FROM NOTIFICATION WHERE id_utilisateur=%s ORDER BY horodatage DESC, "
                     "id_notification DESC LIMIT 100", (current_user.id_utilisateur,))
    except pymysql.err.ProgrammingError as e:
        _absente(e)
        rows = []
    return render_template("notifications.html", titre="Notifications", groupe="Compte", rows=rows)


@bp.post("/lire")
@login_required
def lire():
    nid = request.form.get("id", type=int)
    sql, args = "UPDATE NOTIFICATION SET lue=1 WHERE id_utilisateur=%s", [current_user.id_utilisateur]
    if nid:
        sql += " AND id_notification=%s"
        args.append(nid)
    execute(sql, args)
    return redirect(url_for("notifications.page"))
