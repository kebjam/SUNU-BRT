"""Lecture d'un titre, vente et validation (curseur dans une transaction)."""
from . import regles
from .audit import journaliser
from .notifications import notifier


def charger(cur, sids):
    """Achats encore valables et validations utiles de plusieurs supports, en 3 requêtes au plus."""
    cur.execute("SELECT NOW() n")
    instant = cur.fetchone()["n"]
    achats, vals = {s: [] for s in sids}, {s: [] for s in sids}
    if not sids:
        return instant, achats, vals
    marques = ",".join(["%s"] * len(sids))
    cur.execute("SELECT a.id_support, a.horodatage_achat, p.duree_validite_min, p.nb_voyages, p.libelle FROM ACHAT a "
                f"JOIN PRODUIT_TARIFAIRE p ON p.id_produit=a.id_produit WHERE a.id_support IN ({marques}) "
                "AND a.horodatage_achat + INTERVAL p.duree_validite_min MINUTE > %s", (*sids, instant))
    for a in cur.fetchall():
        achats[a["id_support"]].append(a)
    depuis = min((a["horodatage_achat"] for liste in achats.values() for a in liste), default=instant)
    # depuis le plus ancien achat valable, plus la toute dernière validation de chaque support
    cur.execute("SELECT v.id_support, v.type_validation t, v.horodatage_validation h FROM VALIDATION v "
                f"WHERE v.id_support IN ({marques}) AND (v.horodatage_validation >= %s OR v.horodatage_validation = "
                "(SELECT MAX(x.horodatage_validation) FROM VALIDATION x WHERE x.id_support=v.id_support)) "
                "ORDER BY v.horodatage_validation, v.id_validation", (*sids, depuis))
    for v in cur.fetchall():
        vals[v["id_support"]].append((v["t"], v["h"]))
    return instant, achats, vals


def etats(cur, sids):
    """{support: (instant, titre valable ou None, type de la dernière validation)}"""
    instant, achats, vals = charger(cur, sids)
    return {s: (instant, regles.titre_valable(achats[s], [h for t, h in vals[s] if t == "ENTREE"], instant),
                vals[s][-1][0] if vals[s] else None) for s in sids}


def etat(cur, sid):
    return etats(cur, [sid])[sid]


def verrouiller(cur, sid):
    cur.execute("SELECT s.id_support, s.id_usager, u.date_naissance FROM SUPPORT s "
                "LEFT JOIN USAGER u ON u.id_usager=s.id_usager WHERE s.id_support=%s FOR UPDATE", (sid,))
    s = cur.fetchone()
    if not s:
        raise ValueError("Support inconnu.")
    return s


def vendre(cur, support, pid, canal, moyen, trace=None, auteur=None):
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
    journaliser(cur, "ACHAT", "ACHAT", cur.lastrowid, trace, auteur)
    notifier(cur, f"Achat confirmé : {p['libelle']}, {p['prix_fcfa']} FCFA, support n° {support['id_support']}.",
             colonne="id_usager", valeur=support["id_usager"])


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
