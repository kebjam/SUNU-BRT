"""Moteur CRUD générique piloté par tables_meta."""
import datetime as dt
from decimal import Decimal, InvalidOperation

import pymysql
from flask import flash, redirect, render_template, request, session, url_for

from .db import query, tx
from .services import regles
from .services.export import en_csv
from .services.audit import journaliser
from .tables_meta import DEPENDANTS, EDITABLES, ENUMS, FK, MINIMUM, TABLES, TYPES

LIMITE = 500


def brut(v):
    if isinstance(v, dt.timedelta):
        return f"{v.seconds // 3600:02}:{v.seconds % 3600 // 60:02}"
    if isinstance(v, (dt.date, Decimal)):
        return str(v)
    return v


def colonnes(table):
    return [c.split(":", 1) for c in TABLES[table][0].split(",")]


def cle(table):
    return {"MODELE_BUS": "id_modele", "AGENT_MAINTENANCE": "id_agent",
            "PRODUIT_TARIFAIRE": "id_produit"}.get(table, "id_" + table.lower())


def champs(table):
    res = []
    for nom, libelle in colonnes(table):
        if nom == cle(table):
            continue
        type_ = TYPES.get(nom, "text")
        options = [(v, v.replace("_", " ").lower()) for v in ENUMS[nom]] if nom in ENUMS else None
        if type_ == "fk":
            ref, expr = FK[nom]
            options = [(r["v"], r["l"]) for r in query(f"SELECT r.{nom} v, {expr} l FROM {ref} r ORDER BY l")]
        exemple = regles.FORMATS.get(nom, (None, None))[1]
        if nom == "matricule":
            exemple = regles.MATRICULES[table] + "-0001"
        res.append(dict(nom=nom, libelle=libelle, type=type_.rstrip("?"), requis=not type_.endswith("?"),
                        options=options, min=MINIMUM.get(nom), exemple=exemple))
    return res


def lister(table, titre, groupe):
    bp, slug = request.endpoint.split(".")
    export = "csv" in request.args
    edition = slug if bp == "admin" and table in EDITABLES and not export else None
    select = []
    for nom, _ in colonnes(table):
        ref = FK.get(nom)
        if ref:
            select.append(f"(SELECT {ref[1]} FROM {ref[0]} r WHERE r.{nom}=t.{nom}) AS {nom}")
            if edition:
                select.append(f"t.{nom} AS brut_{nom}")
        else:
            select.append(f"t.{nom}")
    if edition:
        select.append(f"t.{cle(table)} AS pk")
    # identifiants issus uniquement des métadonnées, jamais de la requête HTTP
    ordre = ",".join("t." + x for x in TABLES[table][1].split(","))
    rows = query(f"SELECT {', '.join(select)} FROM {table} t ORDER BY {ordre}" + ("" if export else f" LIMIT {LIMITE}"))
    if export:
        return en_csv(table.lower(), [l for _, l in colonnes(table)],
                      [[brut(r[n]) for n, _ in colonnes(table)] for r in rows])
    if edition:
        for r in rows:
            r["fiche"] = {n: brut(r.get("brut_" + n, r[n])) for n, _ in colonnes(table)} | {"pk": r["pk"]}
    return render_template("liste.html", titre=titre, groupe=groupe, cols=colonnes(table), rows=rows,
                           edition=edition, champs=champs(table) if edition else [],
                           saisie=session.pop("saisie", None) if edition else None)


def lire_formulaire(table, form):
    valeurs = {}
    for nom, libelle in colonnes(table):
        if nom == cle(table):
            continue
        type_ = TYPES.get(nom, "text")
        if type_ == "bool":
            valeurs[nom] = int(nom in form)
            continue
        v = regles.normaliser(nom, form.get(nom, ""))
        if not v:
            if not type_.endswith("?"):
                raise ValueError(f"{libelle} : champ obligatoire.")
            valeurs[nom] = None
            continue
        try:
            base = type_.rstrip("?")
            if base in ("int", "fk"):
                v = int(v)
            elif base == "decimal":
                v = Decimal(v)
            elif base == "date":
                v = dt.date.fromisoformat(v)
            elif base == "time":
                v = dt.time.fromisoformat(v)
        except (ValueError, InvalidOperation):
            raise ValueError(f"{libelle} : valeur invalide.")
        if nom in MINIMUM and v < MINIMUM[nom]:
            raise ValueError(f"{libelle} : minimum {MINIMUM[nom]}.")
        if nom in ENUMS and v not in ENUMS[nom]:
            raise ValueError(f"{libelle} : valeur non autorisée.")
        erreur = regles.erreur_format(table, nom, v) if isinstance(v, str) else None
        if erreur:
            raise ValueError(f"{libelle} : {erreur}")
        valeurs[nom] = v
    if table == "LIGNE" and (erreur := regles.erreur_ligne(valeurs)):
        raise ValueError(erreur)
    return valeurs


def message_base(e):
    code = e.args[0]
    if code == 1062:
        return "Cette valeur existe déjà (elle doit être unique)."
    if code == 1451:
        return "Suppression impossible : cet enregistrement est utilisé ailleurs."
    if code in (1264, 1406, 3819):
        return "Valeur refusée par la base (hors limites ou trop longue)."
    raise e


def limiter_supports(cur, usager, pk):
    """La limite vaut aussi dans l'écran administrateur (création ou changement d'usager)."""
    cur.execute("SELECT id_usager FROM USAGER WHERE id_usager=%s FOR UPDATE", (usager,))
    cur.execute("SELECT COUNT(*) n FROM SUPPORT WHERE id_usager=%s AND id_support<>%s", (usager, pk or 0))
    autres = cur.fetchone()["n"]
    if pk:
        cur.execute("SELECT id_usager FROM SUPPORT WHERE id_support=%s", (pk,))
        ancien = cur.fetchone()
        if ancien and ancien["id_usager"] == usager:
            return
    if erreur := regles.erreur_limite_supports(autres):
        raise ValueError(erreur)


def enregistrer(table, slug):
    pk = request.form.get("pk", type=int)
    try:
        v = lire_formulaire(table, request.form)
        with tx() as cur:
            if table == "SUPPORT" and v["id_usager"]:
                limiter_supports(cur, v["id_usager"], pk)
            if pk:
                cur.execute(f"SELECT * FROM {table} WHERE {cle(table)}=%s FOR UPDATE", (pk,))
                avant = cur.fetchone()
                if not avant:
                    raise ValueError("Cet enregistrement n’existe plus.")
                cur.execute(f"UPDATE {table} SET {', '.join(n + '=%s' for n in v)} WHERE {cle(table)}=%s",
                            (*v.values(), pk))
                journaliser(cur, "MODIFICATION", table, pk, {"avant": avant, "après": v})
            else:
                cur.execute(f"INSERT INTO {table} ({', '.join(v)}) VALUES ({', '.join(['%s'] * len(v))})",
                            tuple(v.values()))
                journaliser(cur, "CREATION", table, cur.lastrowid, v)
        flash("Enregistré.", "success")
    except (ValueError, pymysql.MySQLError) as e:
        flash(str(e) if isinstance(e, ValueError) else message_base(e), "danger")
        session["saisie"] = {k: x for k, x in request.form.items() if k != "csrf_token"}
    return redirect(url_for(f"admin.{slug}"))


def supprimer(table, slug):
    pk = request.form.get("pk", type=int)
    try:
        with tx() as cur:
            usages = []
            for enfant, col, nom in DEPENDANTS.get(table, []):
                cur.execute(f"SELECT COUNT(*) n FROM {enfant} WHERE {col}=%s", (pk,))
                if n := cur.fetchone()["n"]:
                    usages.append(f"{n} {nom}")
            if usages:
                conseil = " Passez plutôt son statut à « hors service »." if table == "BUS" else ""
                raise ValueError(f"Suppression impossible : lié à {', '.join(usages)}.{conseil}")
            cur.execute(f"SELECT * FROM {table} WHERE {cle(table)}=%s", (pk,))
            avant = cur.fetchone()
            cur.execute(f"DELETE FROM {table} WHERE {cle(table)}=%s", (pk,))
            journaliser(cur, "SUPPRESSION", table, pk, avant)
        flash("Supprimé.", "success")
    except (ValueError, pymysql.MySQLError) as e:
        flash(str(e) if isinstance(e, ValueError) else message_base(e), "danger")
    return redirect(url_for(f"admin.{slug}"))
