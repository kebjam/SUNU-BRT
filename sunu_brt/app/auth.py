from functools import wraps

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user

from .db import execute, query, tx
from .services.audit import journaliser

ph = PasswordHasher()
FAUX_HASH = ph.hash("leurre-temps-constant")
bp = Blueprint("auth", __name__)
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Connectez-vous pour continuer."


class User(UserMixin):
    def __init__(self, row):
        self.__dict__.update(row)

    def get_id(self):
        return str(self.id_utilisateur)


@login_manager.user_loader
def load_user(uid):
    rows = query("SELECT * FROM UTILISATEUR WHERE id_utilisateur=%s AND actif=1", (uid,))
    return User(rows[0]) if rows else None


def role_required(*roles):
    def deco(f):
        @wraps(f)
        @login_required
        def inner(*a, **kw):
            if current_user.role != "ADMIN" and current_user.role not in roles:
                abort(403)
            return f(*a, **kw)
        return inner
    return deco


def verifie(hash_, mdp):
    try:
        return ph.verify(hash_, mdp)
    except (VerificationError, InvalidHashError):
        return False


@bp.route("/connexion", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        rows = query("SELECT *, COALESCE(verrouille_jusqua > NOW(), 0) AS verrouille "
                     "FROM UTILISATEUR WHERE login=%s", (request.form.get("login", "").strip(),))
        u = rows[0] if rows else None
        ok = verifie(u["mot_de_passe_hash"] if u else FAUX_HASH, request.form.get("mdp", ""))
        if u and ok and u["actif"] and not u["verrouille"]:
            execute("UPDATE UTILISATEUR SET tentatives_echec=0, verrouille_jusqua=NULL, "
                    "derniere_connexion=NOW() WHERE id_utilisateur=%s", (u["id_utilisateur"],))
            login_user(User(u))
            with tx() as cur:
                journaliser(cur, "CONNEXION", auteur=u["id_utilisateur"])
            return redirect(url_for("accueil"))
        if u and not ok and not u["verrouille"]:
            c = current_app.config
            execute("UPDATE UTILISATEUR SET verrouille_jusqua=IF(tentatives_echec+1>=%s, "
                    "NOW() + INTERVAL %s MINUTE, verrouille_jusqua), "
                    "tentatives_echec=IF(tentatives_echec+1>=%s, 0, tentatives_echec+1) "
                    "WHERE id_utilisateur=%s",
                    (c["MAX_ECHECS"], c["MINUTES_VERROU"], c["MAX_ECHECS"], u["id_utilisateur"]))
        flash("Identifiants invalides.", "danger")
    return render_template("login.html")


@bp.post("/deconnexion")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))


@bp.route("/mot-de-passe", methods=["GET", "POST"])
@login_required
def password():
    if request.method == "POST":
        ancien, nouveau, conf = (request.form.get(k, "") for k in ("ancien", "nouveau", "confirmation"))
        mini = current_app.config["MDP_MIN"]
        if not verifie(current_user.mot_de_passe_hash, ancien):
            flash("Mot de passe actuel incorrect.", "danger")
        elif len(nouveau) < mini or nouveau == ancien:
            flash(f"Le nouveau mot de passe doit être différent et faire au moins {mini} caractères.", "danger")
        elif nouveau != conf:
            flash("La confirmation ne correspond pas.", "danger")
        else:
            execute("UPDATE UTILISATEUR SET mot_de_passe_hash=%s, doit_changer_mdp=0 WHERE id_utilisateur=%s",
                    (ph.hash(nouveau), current_user.id_utilisateur))
            flash("Mot de passe modifié.", "success")
            return redirect(url_for("accueil"))
    return render_template("password.html")
