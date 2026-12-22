"""Règles métier et formats en fonctions pures."""
import re
from datetime import datetime, timedelta

FORMATS = {
    "numero_parc": (r"BRT-\d{3}", "BRT-001"),
    "immatriculation": (r"[A-Z]{2}-\d{3}-[A-Z]{2}", "AA-123-AA"),
    "telephone": (r"\+221(70|75|76|77|78)\d{7}", "+221771234567"),
}
MATRICULES = {"CONDUCTEUR": "CND", "CONTROLEUR": "CTR", "AGENT_MAINTENANCE": "AGM"}


def normaliser(nom, valeur):
    valeur = valeur.strip()
    if nom in ("numero_parc", "immatriculation", "matricule", "code_ligne"):
        return valeur.upper()
    if nom == "telephone":
        valeur = valeur.replace(" ", "")
        return "+221" + valeur if len(valeur) == 9 and valeur.isdigit() else valeur
    return valeur


def erreur_format(table, nom, valeur):
    motif, exemple = FORMATS.get(nom, (None, None))
    if nom == "matricule":
        motif, exemple = MATRICULES[table] + r"-\d{4}", MATRICULES[table] + "-0001"
    if motif and not re.fullmatch(motif, valeur):
        return f"Format attendu : {exemple}."
    return None


def erreur_ligne(valeurs):
    if valeurs["heure_fin"] <= valeurs["heure_debut"]:
        return "L’heure de fin doit être après l’heure de début."
    return None


def deplacer(liste, i, delta):
    j = i + delta
    copie = list(liste)
    if 0 <= i < len(copie) and 0 <= j < len(copie):
        copie[i], copie[j] = copie[j], copie[i]
    return copie


def erreur_passages(passages, sens):
    """passages : liste de (id_ligne, ordre_station, heure_prevue). Règles 1 et 2."""
    if len(passages) < 2:
        return "Un voyage a au moins 2 passages."
    if len({p[0] for p in passages}) > 1:
        return "Tous les passages doivent être sur la même ligne."
    tries = sorted(passages, key=lambda p: p[2])
    signe = 1 if sens == "ALLER" else -1
    for a, b in zip(tries, tries[1:]):
        if a[2] >= b[2] or (b[1] - a[1]) * signe <= 0:
            return "Les heures doivent suivre l’ordre des arrêts, selon le sens du voyage."
    return None


def chevauche(debut1, fin1, debut2, fin2):
    return debut1 < fin2 and debut2 < fin1


def erreur_affectation(statut_bus, intervalle, voyages_bus, voyages_conducteur):
    """Règles 3 et 4. intervalle = (début, fin) ; voyages_* = liste de tels intervalles."""
    if statut_bus != "EN_SERVICE":
        return "Seul un bus en service peut être affecté à un voyage."
    if any(chevauche(*intervalle, *v) for v in voyages_bus):
        return "Ce bus a déjà un voyage sur ce créneau."
    if any(chevauche(*intervalle, *v) for v in voyages_conducteur):
        return "Ce conducteur a déjà un voyage sur ce créneau."
    return None


def retard_min(prevue, reelle):
    return int((reelle - prevue).total_seconds() // 60)


def erreur_sequence(dernier_type, type_):
    """Règle 6."""
    if type_ == "ENTREE" and dernier_type == "ENTREE":
        return "Une entrée est déjà ouverte sur ce support : validez la sortie ou faites-la régulariser."
    if type_ == "SORTIE" and dernier_type != "ENTREE":
        return "Aucune entrée ouverte : une sortie doit suivre une entrée."
    return None


def titre_valable(achats, entrees, instant):
    """Règle 7. achats : dicts (horodatage_achat, duree_validite_min, nb_voyages) ; entrees : horodatages.
    Renvoie (achat, expiration, voyages restants ou None) ou None."""
    valables = []
    for a in achats:
        debut = a["horodatage_achat"]
        fin = debut + timedelta(minutes=a["duree_validite_min"])
        utilises = sum(1 for e in entrees if e >= debut)
        if debut <= instant < fin and (a["nb_voyages"] is None or utilises < a["nb_voyages"]):
            restants = None if a["nb_voyages"] is None else a["nb_voyages"] - utilises
            valables.append((a, fin, restants))
    valables.sort(key=lambda v: (v[0]["nb_voyages"] is not None, v[0]["horodatage_achat"]))
    return valables[0] if valables else None


def erreur_age(reserve, naissance, jour):
    """Règle 8."""
    if not reserve:
        return None
    if naissance is None:
        return "Ce produit exige un support rattaché à un usager de moins de 25 ans."
    age = jour.year - naissance.year - ((jour.month, jour.day) < (naissance.month, naissance.day))
    return "Ce produit est réservé aux moins de 25 ans." if age >= 25 else None


def resultat_controle(support_presente, achats, validations, instant):
    """Règle 9. validations : liste triée de (type, horodatage).
    Si une entrée est ouverte, elle consomme le titre contrôlé : on ne la compte pas."""
    if not support_presente:
        return "SANS_TITRE"
    ouverte = bool(validations) and validations[-1][0] == "ENTREE"
    passees = validations[:-1] if ouverte else validations
    if not titre_valable(achats, [h for t, h in passees if t == "ENTREE"], instant):
        return "TITRE_NON_VALABLE"
    return "CONFORME" if ouverte else "NON_VALIDE"


def erreur_intervention(debut, fin, autres):
    """Règle 5. autres : (début, fin) ; fin None = intervention en cours."""
    if fin is not None and fin < debut:
        return "La date de fin doit suivre la date de début."
    infini = datetime.max
    if any(chevauche(debut, fin or infini, d, f or infini) for d, f in autres):
        return "Ce bus a déjà une intervention sur cette période."
    return None


def controleur_du_controle(role, id_lie, saisie):
    """Règle 10 : le contrôleur vient du compte ; seul l'ADMIN peut en désigner un (tracé)."""
    return saisie if role == "ADMIN" else id_lie


def erreur_limite_supports(deja):
    return "3 supports au maximum par usager." if deja >= 3 else None


def bientot_expire(restant, duree_min):
    """Alerte dans le dernier quart de la validité, au plus 3 jours avant la fin."""
    seuil = min(timedelta(days=3), timedelta(minutes=duree_min) / 4)
    return timedelta(0) < restant <= seuil


CRITERES = {"PONCTUALITE": "Ponctualité", "CONFORT": "Confort", "PROPRETE": "Propreté", "SECURITE": "Sécurité",
            "ACCUEIL": "Accueil"}


def erreur_avis(note, critere, commentaire):
    if note not in (1, 2, 3, 4, 5):
        return "La note va de 1 à 5."
    if critere not in CRITERES:
        return "Critère inconnu."
    return "Commentaire limité à 500 caractères." if len(commentaire) > 500 else None


SEUIL_RETARD_MIN = 5


def periode(du, au, jour):
    """Dates ISO saisies ; par défaut les 30 derniers jours. Bornes remises dans l'ordre."""
    def lire(texte, defaut):
        try:
            d = datetime.fromisoformat(texte).date()
        except (TypeError, ValueError):
            return defaut
        return d if 2000 <= d.year <= 2100 else defaut
    a, b = lire(du, jour - timedelta(days=29)), lire(au, jour)
    return (a, b) if a <= b else (b, a)
