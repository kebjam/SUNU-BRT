"""Lecture d'un titre, vente et validation (curseur dans une transaction)."""
from . import regles
from .audit import journaliser


def etat(cur, sid):
    """(instant, titre valable ou None, type de la dernière validation)."""
    cur.execute("SELECT NOW() n")
    instant = cur.fetchone()["n"]
    cur.execute("SELECT a.horodatage_achat, p.duree_validite_min, p.nb_voyages, p.libelle FROM ACHAT a "
                "JOIN PRODUIT_TARIFAIRE p ON p.id_produit=a.id_produit WHERE a.id_support=%s", (sid,))
    achats = cur.fetchall()
    cur.execute("SELECT type_validation t, horodatage_validation h FROM VALIDATION WHERE id_support=%s "
                "ORDER BY horodatage_validation, id_validation", (sid,))
    vals = cur.fetchall()
    titre = regles.titre_valable(achats, [v["h"] for v in vals if v["t"] == "ENTREE"], instant)
    return instant, titre, vals[-1]["t"] if vals else None


def verrouiller(cur, sid):
    cur.execute("SELECT s.id_support, s.id_usager, u.date_naissance FROM SUPPORT s "
                "LEFT JOIN USAGER u ON u.id_usager=s.id_usager WHERE s.id_support=%s FOR UPDATE", (sid,))
    s = cur.fetchone()
    if not s:
        raise ValueError("Support inconnu.")
    return s


def vendre(cur, support, pid, canal, moyen, trace=None):
    cur.execute("SELECT * FROM PRODUIT_TARIFAIRE WHERE id_produit=%s", (pid,))
    p = cur.fetchone()
    cur.execute("SELECT NOW() n")
    instant = cur.fetchone()["n"]
    if not p:
        raise ValueError("Produit inconnu.")
    if erreur := regles.erreur_age(p["reserve_moins_25_ans"], support["date_naissance"], instant.date()):
        raise ValueError(erreur)
    cur.execute("INSERT INTO ACHAT (horodatage_achat, canal_vente, moyen_paiement, montant_fcfa, id_support, id_produit) "
                "VALUES (%s,%s,%s,%s,%s,%s)", (instant, canal, moyen, p["prix_fcfa"], support["id_support"], pid))
    journaliser(cur, "ACHAT", "ACHAT", cur.lastrowid, trace)


def valider(cur, sid, station, type_):
    verrouiller(cur, sid)
    instant, titre, dernier = etat(cur, sid)
    if erreur := regles.erreur_sequence(dernier, type_):
        raise ValueError(erreur)
    if type_ == "ENTREE" and not titre:
        raise ValueError("Entrée refusée : aucun titre valable (expiré, épuisé ou jamais acheté).")
    cur.execute("INSERT INTO VALIDATION (horodatage_validation, type_validation, id_support, id_station) "
                "VALUES (%s,%s,%s,%s)", (instant, type_, sid, station))
    return cur.lastrowid
