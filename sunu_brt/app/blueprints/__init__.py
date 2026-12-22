"""Un Blueprint par espace, construit à partir du menu."""
from functools import partial, update_wrapper

from flask import Blueprint, render_template

from ..auth import role_required
from ..crud import enregistrer, lister, supprimer
from ..services import arrets, avis, comptes, borne, client, conduite, controle, incidents, maintenance, tableau, voyages
from ..tables_meta import EDITABLES

# rôle -> (préfixe, nom, [(groupe, adresse, libellé, icône, table ou None)])
ESPACES = {
    "ADMIN": ("admin", "Administration", [
        ("Pilotage", "tableau-de-bord", "Tableau de bord", "speedometer2", None),
        ("Réseau", "lignes", "Lignes", "signpost-split", "LIGNE"),
        ("Réseau", "stations", "Stations", "geo-alt", "STATION"),
        ("Réseau", "arrets", "Arrêts", "list-ol", "ARRET"),
        ("Flotte", "modeles", "Modèles", "boxes", "MODELE_BUS"),
        ("Flotte", "bus", "Bus", "bus-front", "BUS"),
        ("Flotte", "interventions", "Interventions", "wrench", "INTERVENTION"),
        ("Personnel", "conducteurs", "Conducteurs", "person-badge", "CONDUCTEUR"),
        ("Personnel", "controleurs", "Contrôleurs", "person-check", "CONTROLEUR"),
        ("Personnel", "agents", "Agents", "person-gear", "AGENT_MAINTENANCE"),
        ("Exploitation", "voyages", "Voyages", "calendar3", "VOYAGE"),
        ("Exploitation", "incidents", "Incidents", "exclamation-triangle", "INCIDENT"),
        ("Exploitation", "avis", "Avis clients", "star", None),
        ("Billetterie", "usagers", "Usagers", "people", "USAGER"),
        ("Billetterie", "supports", "Supports", "credit-card", "SUPPORT"),
        ("Billetterie", "produits", "Produits", "tags", "PRODUIT_TARIFAIRE"),
        ("Billetterie", "achats", "Achats", "cart", "ACHAT"),
        ("Billetterie", "validations", "Validations", "door-open", "VALIDATION"),
        ("Billetterie", "borne", "Borne simulée", "upc-scan", None),
        ("Contrôles", "controles", "Contrôles", "shield-check", "CONTROLE"),
        ("Administration", "comptes", "Comptes", "key", "UTILISATEUR"),
        ("Administration", "audit", "Audit", "journal-text", "JOURNAL_AUDIT"),
        ("Administration", "correction", "Correction d’urgence", "cone-striped", None),
    ]),
    "CLIENT": ("client", "Espace client", [
        ("Espace client", "mon-espace", "Mon espace", "house", None),
        ("Espace client", "supports", "Mes supports", "credit-card", None),
        ("Espace client", "acheter", "Acheter un titre", "cart-plus", None),
        ("Espace client", "historique", "Historique", "clock-history", None),
        ("Espace client", "avis", "Donner mon avis", "star", None),
        ("Espace client", "lignes", "Lignes et horaires", "signpost-split", "LIGNE"),
    ]),
    "CONDUCTEUR": ("conducteur", "Espace conducteur", [
        ("Conduite", "voyages", "Mes voyages du jour", "calendar-day", None),
        ("Conduite", "bus", "Mon bus", "bus-front", None),
        ("Conduite", "incident", "Signaler un incident", "exclamation-triangle", None),
    ]),
    "CONTROLEUR": ("controleur", "Espace contrôleur", [
        ("Contrôle", "verifier", "Vérifier un titre", "upc-scan", None),
        ("Contrôle", "nouveau", "Nouveau contrôle", "plus-circle", None),
        ("Contrôle", "historique", "Mes contrôles", "shield-check", None),
    ]),
    "AGENT_MAINTENANCE": ("maintenance", "Espace maintenance", [
        ("Maintenance", "flotte", "Flotte", "bus-front", "BUS"),
        ("Maintenance", "interventions", "Interventions", "wrench", "INTERVENTION"),
    ]),
}


def menu(role):
    """Onglets visibles : [(endpoint, groupe, libellé, icône)]. L'ADMIN voit tout."""
    roles = ESPACES if role == "ADMIN" else [role]
    return [(f"{ESPACES[r][0]}.{slug}", g, lib, ico)
            for r in roles for g, slug, lib, ico, _ in ESPACES[r][2]]


def _vue(role, groupe, titre, table):
    @role_required(role)
    def vue():
        if table:
            return lister(table, titre, groupe)
        return render_template("bientot.html", titre=titre, groupe=groupe)
    return vue


# écrans écrits à la main : ils remplacent le moteur générique
SPECIFIQUES = {"ADMIN": (arrets, comptes, voyages, incidents, borne, maintenance.ADMIN, tableau, avis.ADMIN), "CONDUCTEUR": (conduite,),
               "CLIENT": (client, avis),
               "CONTROLEUR": (controle,), "AGENT_MAINTENANCE": (maintenance,)}


def _blueprint(role, prefixe, onglets):
    bp = Blueprint(prefixe, __name__, url_prefix=f"/{prefixe}")
    for groupe, slug, titre, _, table in onglets:
        if slug in {r[1] for m in SPECIFIQUES.get(role, ()) for r in m.ROUTES}:
            continue
        bp.add_url_rule(f"/{slug}", slug, _vue(role, groupe, titre, table))
        if role == "ADMIN" and table in EDITABLES:
            for nom, f in (("enregistrer", enregistrer), ("supprimer", supprimer)):
                bp.add_url_rule(f"/{slug}/{nom}", f"{slug}_{nom}",
                                role_required("ADMIN")(update_wrapper(partial(f, table, slug), f)), methods=["POST"])
    for module in SPECIFIQUES.get(role, ()):
        for regle, nom, f, methodes in module.ROUTES:
            bp.add_url_rule(regle, nom, role_required(role)(f), methods=methodes)
    return bp


BLUEPRINTS = [_blueprint(r, p, o) for r, (p, _, o) in ESPACES.items()]
