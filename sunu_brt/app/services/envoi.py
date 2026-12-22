"""Refus côté serveur d'un formulaire envoyé deux fois (jeton à usage unique)."""
import pymysql
from flask import current_app, flash, redirect, request, url_for
from flask_login import current_user

from ..db import tx


def refuser_double_envoi():
    jeton = request.form.get("_jeton", "") if request.method == "POST" else ""
    if not jeton or not current_user.is_authenticated:
        return None
    try:
        with tx() as cur:
            cur.execute("DELETE FROM JETON WHERE cree_le < NOW() - INTERVAL 1 DAY")
            cur.execute("INSERT INTO JETON (jeton) VALUES (%s)", (f"{current_user.id_utilisateur}:{jeton[:40]}",))
    except pymysql.IntegrityError:
        flash("Demande déjà reçue : vérifiez le résultat avant de recommencer.", "warning")
        return redirect(request.referrer or url_for("accueil"))
    except pymysql.err.ProgrammingError as e:
        if e.args[0] != 1146:
            raise
        current_app.logger.warning("Table JETON absente : importez migrations/v10.sql")
    return None
