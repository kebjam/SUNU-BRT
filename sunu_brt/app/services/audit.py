import json

from flask_login import current_user


def journaliser(cur, action, table=None, cible=None, details=None, auteur=None):
    cur.execute("INSERT INTO JOURNAL_AUDIT (id_utilisateur, action, table_cible, id_cible, details_json) "
                "VALUES (%s,%s,%s,%s,%s)",
                (auteur or current_user.id_utilisateur, action, table, None if cible is None else str(cible),
                 json.dumps(details, default=str, ensure_ascii=False) if details else None))
