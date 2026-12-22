import secrets
from pathlib import Path

import click
import pymysql
from flask import Flask, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import CSRFProtect

from .auth import bp as auth_bp, login_manager, ph
from .blueprints import BLUEPRINTS, menu
from .config import Config
from .crud import brut
from .db import execute, liberer, query, tx
from .services.envoi import refuser_double_envoi
from .services.notifications import bp as notifications_bp, non_lues

RACINE = Path(__file__).resolve().parent.parent


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY manquante : copiez .env.example vers .env et remplissez-le.")
    app.teardown_appcontext(liberer)
    CSRFProtect(app)
    app.before_request(refuser_double_envoi)
    app.add_template_global(lambda: secrets.token_hex(16), "jeton_unique")
    app.add_template_filter(brut)
    login_manager.init_app(app)
    for bp in (auth_bp, notifications_bp, *BLUEPRINTS):
        app.register_blueprint(bp)

    @app.get("/")
    @login_required
    def accueil():
        return redirect(url_for(menu(current_user.role)[0][0]))

    @app.get("/a-propos")
    @login_required
    def apropos():
        return render_template("apropos.html", titre="À propos", groupe="Aide")

    @app.get("/guide")
    @login_required
    def guide():
        return render_template("guide.html", titre="Guide d’utilisation", groupe="Aide")

    @app.before_request
    def forcer_changement():
        if request.endpoint not in ("static", "auth.password", "auth.logout") \
                and current_user.is_authenticated and current_user.doit_changer_mdp:
            return redirect(url_for("auth.password"))

    @app.context_processor
    def contexte():
        if not current_user.is_authenticated:
            return {"menu": [], "non_lues": 0}
        return {"menu": menu(current_user.role), "non_lues": non_lues()}

    @app.errorhandler(403)
    def interdit(_):
        return render_template("erreur.html", message="Vous n’avez pas accès à cette page."), 403

    @app.errorhandler(pymysql.err.OperationalError)
    def base_injoignable(e):
        app.logger.error(e)
        return "Base de données injoignable. Vérifiez .env puis réessayez.", 503

    @app.cli.command("init-db")
    def init_db():
        """Crée les tables et charge les données de démonstration (base vide)."""
        mdp = click.prompt("Mot de passe des comptes de démonstration", hide_input=True,
                           confirmation_prompt=True)
        if len(mdp) < app.config["MDP_MIN"]:
            raise click.ClickException(f"Au moins {app.config['MDP_MIN']} caractères.")
        for fichier in ("schema.sql", "seed.sql"):
            with tx() as cur:
                for ordre in (RACINE / fichier).read_text(encoding="utf-8").split(";"):
                    if ordre.strip():
                        cur.execute(ordre)
        execute("UPDATE UTILISATEUR SET mot_de_passe_hash=%s WHERE mot_de_passe_hash='!'", (ph.hash(mdp),))
        click.echo("Base prête. Comptes : client, conducteur, controleur, agent.")

    @app.cli.command("demo-data")
    def demo_data():
        """Ajoute des voyages, titres, contrôles et incidents datés d'aujourd'hui."""
        from .services.demo import charger
        try:
            bilan = charger()
        except ValueError as e:
            raise click.ClickException(str(e))
        click.echo("Ajouté : " + ", ".join(f"{n} {nom}" for nom, n in bilan.items()))

    @app.cli.command("create-admin")
    def create_admin():
        """Crée l'unique compte propriétaire à partir de .env."""
        import os
        login, mdp = os.getenv("ADMIN_LOGIN"), os.getenv("ADMIN_PASSWORD")
        if not login or not mdp or len(mdp) < app.config["MDP_MIN"]:
            raise click.ClickException("ADMIN_LOGIN et ADMIN_PASSWORD (10 caractères min.) requis dans .env.")
        if query("SELECT 1 FROM UTILISATEUR WHERE est_proprietaire=1"):
            raise click.ClickException("Le compte propriétaire existe déjà.")
        execute("INSERT INTO UTILISATEUR (login, mot_de_passe_hash, role, est_proprietaire, doit_changer_mdp) "
                "VALUES (%s,%s,'ADMIN',1,1)", (login, ph.hash(mdp)))
        click.echo("Compte propriétaire créé.")

    return app
