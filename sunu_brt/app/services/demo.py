"""Données de démonstration datées d'aujourd'hui. Relançable sans doublons."""
from datetime import timedelta

from ..db import tx
from . import titres
from .controle import _resultat
from .voyages import verifier


def _liste(cur, sql, args=()):
    cur.execute(sql, args)
    return cur.fetchall()


def _voyages(cur, bilan):
    # les conducteurs qui ont un compte passent en premier
    conducteurs = _liste(cur, "SELECT c.id_conducteur id FROM CONDUCTEUR c LEFT JOIN UTILISATEUR u "
                              "ON u.id_conducteur=c.id_conducteur ORDER BY u.id_utilisateur IS NULL, c.id_conducteur")
    bus = [b["id_bus"] for b in _liste(cur, "SELECT id_bus FROM BUS WHERE statut='EN_SERVICE' ORDER BY id_bus")]
    lignes = _liste(cur, "SELECT id_ligne FROM ARRET GROUP BY id_ligne HAVING COUNT(*)>=2 ORDER BY id_ligne")
    cur.execute("SELECT NOW() n")
    maintenant = cur.fetchone()["n"].replace(second=0, microsecond=0)
    for i, c in enumerate(conducteurs[:max(4, len(conducteurs) // 2)]):
        if not lignes or _liste(cur, "SELECT 1 FROM VOYAGE WHERE id_conducteur=%s AND date_voyage=CURDATE()", (c["id"],)):
            continue
        ligne = lignes[i % len(lignes)]["id_ligne"]
        sens = "ALLER" if i % 2 == 0 else "RETOUR"
        arrets = [a["ordre_station"] for a in _liste(
            cur, "SELECT ordre_station FROM ARRET WHERE id_ligne=%s ORDER BY ordre_station", (ligne,))]
        if sens == "RETOUR":
            arrets.reverse()
        depart = maintenant - timedelta(minutes=20)
        heures = [depart + timedelta(minutes=3 * n) for n in range(len(arrets))]
        for b in bus:
            try:
                verifier(cur, b, c["id"], (heures[0], heures[-1]))
            except ValueError:
                continue
            cur.execute("INSERT INTO VOYAGE (date_voyage, sens, id_bus, id_conducteur) VALUES (CURDATE(),%s,%s,%s)",
                        (sens, b, c["id"]))
            vid = cur.lastrowid
            cur.executemany(
                "INSERT INTO PASSAGE (id_voyage, id_ligne, ordre_station, heure_passage_prevue, heure_passage_reelle) "
                "VALUES (%s,%s,%s,%s,%s)",
                [(vid, ligne, o, h, h + timedelta(minutes=i % 4) if h + timedelta(minutes=i % 4) <= maintenant else None)
                 for o, h in zip(arrets, heures)])
            bilan["voyages"] += 1
            break


def _titres(cur, auteur, bilan):
    supports = _liste(cur, "SELECT s.id_support id FROM SUPPORT s LEFT JOIN UTILISATEUR u ON u.id_usager=s.id_usager "
                           "WHERE s.id_usager IS NOT NULL ORDER BY u.id_utilisateur IS NULL, s.id_support LIMIT 3")
    produit = _liste(cur, "SELECT id_produit FROM PRODUIT_TARIFAIRE WHERE portee='TOUTES_ZONES' AND "
                          "reserve_moins_25_ans=0 ORDER BY nb_voyages IS NOT NULL, duree_validite_min DESC LIMIT 1")
    station = _liste(cur, "SELECT id_station FROM STATION ORDER BY id_station LIMIT 1")
    if not produit or not station:
        return []
    for i, s in enumerate(supports):
        support = titres.verrouiller(cur, s["id"])
        _, titre, dernier = titres.etat(cur, s["id"])
        if not titre and dernier != "ENTREE":
            titres.vendre(cur, support, produit[0]["id_produit"], "GUICHET", "ESPECES", {"démo": True}, auteur)
            bilan["achats"] += 1
            _, titre, _ = titres.etat(cur, s["id"])
        # le 1er est en trajet, le 3e a fait entrée puis sortie, le 2e n'a pas validé
        deja = _liste(cur, "SELECT 1 FROM VALIDATION WHERE id_support=%s AND DATE(horodatage_validation)=CURDATE()",
                      (s["id"],))
        if titre and i != 1 and dernier != "ENTREE" and not deja:
            for type_ in ["ENTREE"] if i == 0 else ["ENTREE", "SORTIE"]:
                titres.valider(cur, s["id"], station[0]["id_station"], type_)
                bilan["validations"] += 1
    return supports


def _controles_et_incident(cur, supports, bilan):
    voyage = _liste(cur, "SELECT p.id_voyage FROM PASSAGE p GROUP BY p.id_voyage HAVING NOW() BETWEEN "
                         "MIN(p.heure_passage_prevue) AND MAX(p.heure_passage_prevue) ORDER BY p.id_voyage LIMIT 1")
    if not voyage:
        return
    vid = voyage[0]["id_voyage"]
    controleur = _liste(cur, "SELECT c.id_controleur id FROM CONTROLEUR c LEFT JOIN UTILISATEUR u ON "
                             "u.id_controleur=c.id_controleur ORDER BY u.id_utilisateur IS NULL, c.id_controleur LIMIT 1")
    if controleur and not _liste(cur, "SELECT 1 FROM CONTROLE WHERE id_controleur=%s AND "
                                      "DATE(horodatage_controle)=CURDATE()", (controleur[0]["id"],)):
        cas = [("SANS_TITRE", 10000, None)]
        if supports and _resultat(cur, supports[0]["id"]) == "CONFORME":
            cas.append(("CONFORME", None, supports[0]["id"]))
        for resultat, amende, sid in cas:
            cur.execute("INSERT INTO CONTROLE (horodatage_controle, resultat, montant_amende_fcfa, id_controleur, "
                        "id_voyage, id_support) VALUES (NOW(),%s,%s,%s,%s,%s)",
                        (resultat, amende, controleur[0]["id"], vid, sid))
            bilan["contrôles"] += 1
    auteur = _liste(cur, "SELECT id_utilisateur id FROM UTILISATEUR WHERE role IN ('CONDUCTEUR','ADMIN') "
                         "ORDER BY role='ADMIN', id_utilisateur LIMIT 1")
    if auteur and not _liste(cur, "SELECT 1 FROM INCIDENT WHERE DATE(horodatage)=CURDATE()"):
        cur.execute("INSERT INTO INCIDENT (horodatage, description, gravite, id_voyage, id_utilisateur) "
                    "VALUES (NOW(),%s,'MOYENNE',%s,%s)", ("Ralentissement sur le couloir (démonstration)",
                                                          vid, auteur[0]["id"]))
        bilan["incidents"] += 1


def charger():
    bilan = dict.fromkeys(["voyages", "achats", "validations", "contrôles", "incidents"], 0)
    with tx() as cur:
        _voyages(cur, bilan)
        # les achats et validations de démonstration sont tracés au nom d'un administrateur
        cur.execute("SELECT id_utilisateur FROM UTILISATEUR WHERE role='ADMIN' ORDER BY est_proprietaire DESC LIMIT 1")
        admin = cur.fetchone()
        if not admin:
            raise ValueError("Créez d’abord l’administrateur avec « flask create-admin ».")
        supports = _titres(cur, admin["id_utilisateur"], bilan)
        _controles_et_incident(cur, supports, bilan)
    return bilan
