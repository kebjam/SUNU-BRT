"""Tableau de bord (ADMIN)."""
from flask import render_template

from ..db import query

MOIS = "DATE_FORMAT({c}, '%%Y-%%m') = DATE_FORMAT(CURDATE(), '%%Y-%%m')"


def _un(sql):
    return query(sql, ())[0]["n"]


def _serie(sql):
    rows = query(sql, ())
    return {"labels": [str(r["l"]).replace("_", " ") for r in rows], "valeurs": [int(r["n"]) for r in rows]}


def page():
    achats = MOIS.format(c="horodatage_achat")
    kpi = [
        ("Recettes du mois", f"{int(_un(f'SELECT COALESCE(SUM(montant_fcfa),0) n FROM ACHAT WHERE {achats}'))} FCFA", "cash-coin"),
        ("Validations du jour", _un("SELECT COUNT(*) n FROM VALIDATION WHERE DATE(horodatage_validation)=CURDATE()"), "door-open"),
        ("Bus en service", f"{_un('SELECT COUNT(*) n FROM BUS WHERE statut=' + chr(39) + 'EN_SERVICE' + chr(39))} / {_un('SELECT COUNT(*) n FROM BUS')}", "bus-front"),
        ("Infractions du mois", _un("SELECT COUNT(*) n FROM CONTROLE WHERE resultat<>'CONFORME' AND "
                                    + MOIS.format(c="horodatage_controle")), "shield-exclamation"),
    ]
    series = {
        "canal": _serie(f"SELECT canal_vente l, SUM(montant_fcfa) n FROM ACHAT WHERE {achats} GROUP BY canal_vente"),
        "stations": _serie("SELECT s.nom_station l, COUNT(*) n FROM VALIDATION v JOIN STATION s ON s.id_station=v.id_station "
                           "WHERE v.type_validation='ENTREE' GROUP BY s.id_station, s.nom_station ORDER BY n DESC LIMIT 10"),
        "flotte": _serie("SELECT statut l, COUNT(*) n FROM BUS GROUP BY statut ORDER BY FIELD(statut,'EN_SERVICE','EN_MAINTENANCE','HORS_SERVICE')"),
    }
    return render_template("tableau.html", titre="Tableau de bord", groupe="Pilotage", kpi=kpi, series=series)


ROUTES = [("/tableau-de-bord", "tableau-de-bord", page, ["GET"])]
