"""Tableau de bord (ADMIN)."""
from datetime import date, timedelta

import pymysql
from flask import render_template, request

from ..db import query
from . import regles

KPI = """SELECT
 (SELECT COALESCE(SUM(montant_fcfa),0) FROM ACHAT WHERE horodatage_achat >= DATE_FORMAT(CURDATE(),'%%Y-%%m-01')) recettes,
 (SELECT COUNT(*) FROM VALIDATION WHERE horodatage_validation >= CURDATE()
    AND horodatage_validation < CURDATE() + INTERVAL 1 DAY) validations,
 (SELECT COUNT(*) FROM BUS WHERE statut='EN_SERVICE') en_service, (SELECT COUNT(*) FROM BUS) bus,
 (SELECT COUNT(*) FROM CONTROLE WHERE resultat<>'CONFORME'
    AND horodatage_controle >= DATE_FORMAT(CURDATE(),'%%Y-%%m-01')) infractions"""


# (identifiant, titre, unité, type, requête -> l (libellé), v (valeur), n (effectif), définition)
# {P:col} devient un filtre de période sur la colonne (bornes en paramètres)
GRAPHES = [
    ("jour", "Recettes par jour", "FCFA", "line",
     "SELECT DATE_FORMAT(horodatage_achat,'%%d/%%m') l, SUM(montant_fcfa) v, COUNT(*) n FROM ACHAT "
     "WHERE {P:horodatage_achat} GROUP BY DATE(horodatage_achat), l ORDER BY DATE(horodatage_achat)",
     "Somme des montants des achats de chaque jour. Pas de dénominateur. n : achats."),
    ("heure", "Entrées par heure", "entrées", "bar",
     "SELECT CONCAT(HOUR(horodatage_validation),' h') l, COUNT(*) v, COUNT(*) n FROM VALIDATION "
     "WHERE type_validation='ENTREE' AND {P:horodatage_validation} "
     "GROUP BY HOUR(horodatage_validation), l ORDER BY HOUR(horodatage_validation)",
     "Nombre d’entrées validées, cumulé par heure de la journée. n : entrées."),
    ("produit", "Ventes par produit", "achats", "bar",
     "SELECT p.libelle l, COUNT(*) v, COUNT(*) n FROM ACHAT a JOIN PRODUIT_TARIFAIRE p ON p.id_produit=a.id_produit "
     "WHERE {P:a.horodatage_achat} GROUP BY p.id_produit, p.libelle ORDER BY v DESC",
     "Nombre d’achats de chaque produit. n : achats."),
    ("canal", "Recettes par canal de vente", "FCFA", "bar",
     "SELECT canal_vente l, SUM(montant_fcfa) v, COUNT(*) n FROM ACHAT WHERE {P:horodatage_achat} GROUP BY canal_vente",
     "Somme des montants des achats par canal. n : achats."),
    ("ponctualite", "Ponctualité par ligne", "%", "bar",
     "SELECT l.code_ligne l, ROUND(100*AVG(p.heure_passage_reelle <= p.heure_passage_prevue + INTERVAL "
     f"{regles.SEUIL_RETARD_MIN} MINUTE),1) v, COUNT(*) n FROM PASSAGE p JOIN LIGNE l ON l.id_ligne=p.id_ligne "
     "WHERE p.heure_passage_reelle IS NOT NULL AND {P:p.heure_passage_prevue} "
     "GROUP BY l.id_ligne, l.code_ligne ORDER BY l.code_ligne",
     f"Passages avec au plus {regles.SEUIL_RETARD_MIN} min de retard, divisés par les passages dont l’heure réelle "
     "est connue (date prévue dans la période). n : passages mesurés."),
    ("fraude", "Taux de fraude par mois", "%", "line",
     "SELECT DATE_FORMAT(horodatage_controle,'%%m/%%Y') l, ROUND(100*AVG(resultat<>'CONFORME'),1) v, COUNT(*) n "
     "FROM CONTROLE WHERE {P:horodatage_controle} "
     "GROUP BY DATE_FORMAT(horodatage_controle,'%%Y-%%m'), l ORDER BY DATE_FORMAT(horodatage_controle,'%%Y-%%m')",
     "Contrôles non conformes divisés par tous les contrôles du mois, limités à la période. n : contrôles."),
    ("incidents", "Incidents par gravité", "incidents", "bar",
     "SELECT gravite l, COUNT(*) v, COUNT(*) n FROM INCIDENT WHERE {P:horodatage} GROUP BY gravite "
     "ORDER BY FIELD(gravite,'BASSE','MOYENNE','HAUTE','CRITIQUE')",
     "Nombre d’incidents signalés par niveau de gravité. n : incidents."),
    ("maintenance", "Coût de maintenance par bus", "FCFA", "bar",
     "SELECT b.numero_parc l, SUM(i.cout_fcfa) v, COUNT(*) n FROM INTERVENTION i JOIN BUS b ON b.id_bus=i.id_bus "
     "WHERE {P:i.date_debut} GROUP BY b.id_bus, b.numero_parc ORDER BY v DESC",
     "Somme des coûts des interventions commencées dans la période. n : interventions."),
    ("satisfaction", "Satisfaction moyenne par critère", "note sur 5", "bar",
     "SELECT critere l, ROUND(AVG(note),1) v, COUNT(*) n FROM AVIS WHERE {P:horodatage} GROUP BY critere",
     "Somme des notes divisée par le nombre d’avis du critère. n : avis."),
    ("stations", "Entrées : 10 premières stations", "entrées", "bar",
     "SELECT s.nom_station l, COUNT(*) v, COUNT(*) n FROM VALIDATION x JOIN STATION s ON s.id_station=x.id_station "
     "WHERE x.type_validation='ENTREE' AND {P:x.horodatage_validation} "
     "GROUP BY s.id_station, s.nom_station ORDER BY v DESC LIMIT 10",
     "Nombre d’entrées validées dans chaque station. n : entrées."),
    ("flotte", "Répartition de la flotte", "bus", "doughnut",
     "SELECT statut l, COUNT(*) v, COUNT(*) n FROM BUS GROUP BY statut",
     "Nombre de bus par statut, situation actuelle (la période ne s’applique pas). n : bus."),
]


def _serie(sql, bornes):
    args = []
    while "{P:" in sql:
        i = sql.index("{P:")
        j = sql.index("}", i)
        col = sql[i + 3:j]
        sql = sql[:i] + f"{col} >= %s AND {col} < %s" + sql[j + 1:]
        args += bornes
    try:
        rows = query(sql, tuple(args))
    except pymysql.err.ProgrammingError as e:
        if e.args[0] != 1146:
            raise
        rows = []
    return {"labels": [regles.CRITERES.get(str(r["l"]), str(r["l"]).replace("_", " ")) for r in rows],
            "valeurs": [float(r["v"] or 0) for r in rows], "n": [int(r["n"]) for r in rows]}


def page():
    k = query(KPI, ())[0]
    kpi = [("Recettes du mois", f"{int(k['recettes'])} FCFA", "cash-coin"),
           ("Validations du jour", k["validations"], "door-open"),
           ("Bus en service", f"{k['en_service']} / {k['bus']}", "bus-front"),
           ("Infractions du mois", k["infractions"], "shield-exclamation")]
    du, au = regles.periode(request.args.get("du"), request.args.get("au"), date.today())
    bornes = [du, au + timedelta(days=1)]
    graphes = [dict(id=i, titre=titre, unite=u, type=ty, definition=d, **_serie(sql, bornes))
               for i, titre, u, ty, sql, d in GRAPHES]
    return render_template("tableau.html", titre="Tableau de bord", groupe="Pilotage", kpi=kpi, graphes=graphes,
                           du=du, au=au)


ROUTES = [("/tableau-de-bord", "tableau-de-bord", page, ["GET"])]
