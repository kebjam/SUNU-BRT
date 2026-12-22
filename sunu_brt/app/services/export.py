import csv
import io

from flask import Response


def _sur(v):
    # évite qu'un tableur interprète un texte saisi comme une formule
    if isinstance(v, str) and v.startswith(("=", "@", "+", "-", "\t", "\r")) and not v[1:].isdigit():
        return "'" + v
    return v


def en_csv(nom, entetes, lignes):
    f = io.StringIO()
    w = csv.writer(f, delimiter=";")
    w.writerow(entetes)
    w.writerows([[_sur(v) for v in ligne] for ligne in lignes])
    return Response("\ufeff" + f.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={nom}.csv"})
