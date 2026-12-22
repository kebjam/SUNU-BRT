"""Comptes : création liée à une personne, activation, mot de passe, suppression."""
import pymysql
from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..db import query, tx
from .audit import journaliser

# rôle -> (table, clé)
PERSONNES = {"CLIENT": ("USAGER", "id_usager"), "CONDUCTEUR": ("CONDUCTEUR", "id_conducteur"),
             "CONTROLEUR": ("CONTROLEUR", "id_controleur"),
             "AGENT_MAINTENANCE": ("AGENT_MAINTENANCE", "id_agent")}


def page():
    comptes = query("SELECT id_utilisateur, login, role, actif, est_proprietaire, derniere_connexion "
                    "FROM UTILISATEUR ORDER BY login")
    sql = " UNION ALL ".join(
        f"SELECT '{role}' role, p.{col} id, p.prenom, p.nom FROM {table} p WHERE NOT EXISTS "
        f"(SELECT 1 FROM UTILISATEUR u WHERE u.{col}=p.{col})" for role, (table, col) in PERSONNES.items())
    personnes = [(f"{r['role']}:{r['id']}", f"{r['role'].replace('_', ' ').capitalize()} : {r['prenom']} {r['nom']}")
                 for r in query(sql + " ORDER BY role, nom")]
    return render_template("comptes.html", titre="Comptes", groupe="Administration", comptes=comptes,
                           personnes=personnes)


def _mdp():
    from ..auth import ph
    mdp = request.form.get("mdp", "")
    if len(mdp) < current_app.config["MDP_MIN"]:
        raise ValueError(f"Mot de passe : au moins {current_app.config['MDP_MIN']} caractères.")
    return ph.hash(mdp)


def agir():
    action = request.form.get("action")
    uid = request.form.get("id", type=int)
    try:
        with tx() as cur:
            if action == "creer":
                login = request.form.get("login", "").strip()
                role, _, pid = request.form.get("personne", "").partition(":")
                if not login or (role != "ADMIN" and (role not in PERSONNES or not pid.isdigit())):
                    raise ValueError("Identifiant et personne obligatoires.")
                col = "" if role == "ADMIN" else ", " + PERSONNES[role][1]
                vals = [login, _mdp(), role] + ([] if role == "ADMIN" else [int(pid)])
                cur.execute(f"INSERT INTO UTILISATEUR (login, mot_de_passe_hash, role{col}, doit_changer_mdp) "
                            f"VALUES ({'%s,' * len(vals)}1)", vals)
                journaliser(cur, "CREATION", "UTILISATEUR", cur.lastrowid, {"login": login, "role": role})
            else:
                cur.execute("SELECT login, est_proprietaire FROM UTILISATEUR WHERE id_utilisateur=%s FOR UPDATE", (uid,))
                u = cur.fetchone()
                if not u or u["est_proprietaire"]:
                    raise ValueError("Le compte propriétaire ne peut pas être modifié ici.")
                if uid == current_user.id_utilisateur:
                    raise ValueError("Vous ne pouvez pas agir sur votre propre compte.")
                if action == "basculer":
                    cur.execute("UPDATE UTILISATEUR SET actif = NOT actif WHERE id_utilisateur=%s", (uid,))
                elif action == "mdp":
                    cur.execute("UPDATE UTILISATEUR SET mot_de_passe_hash=%s, doit_changer_mdp=1, tentatives_echec=0, "
                                "verrouille_jusqua=NULL WHERE id_utilisateur=%s", (_mdp(), uid))
                elif action == "supprimer":
                    cur.execute("SELECT (SELECT COUNT(*) FROM JOURNAL_AUDIT WHERE id_utilisateur=%s) + "
                                "(SELECT COUNT(*) FROM INCIDENT WHERE id_utilisateur=%s) n", (uid, uid))
                    if cur.fetchone()["n"]:
                        raise ValueError("Ce compte a un historique : désactivez-le plutôt.")
                    cur.execute("DELETE FROM UTILISATEUR WHERE id_utilisateur=%s", (uid,))
                else:
                    raise ValueError("Action inconnue.")
                journaliser(cur, action.upper(), "UTILISATEUR", uid, {"login": u["login"]})
        flash("Enregistré.", "success")
    except ValueError as e:
        flash(str(e), "danger")
    except pymysql.IntegrityError:
        flash("Cet identifiant existe déjà ou la personne n’est pas valide.", "danger")
    return redirect(url_for("admin.comptes"))


ROUTES = [("/comptes", "comptes", page, ["GET"]), ("/comptes/agir", "comptes_agir", agir, ["POST"])]
