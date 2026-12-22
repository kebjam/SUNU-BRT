# SUNU BRT (projet académique, non officiel)
Python 3.11, base MySQL/MariaDB.

    python -m venv .venv
    source .venv/bin/activate        # Windows : .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env             # Windows : copy ; puis remplir
    python check_freedb.py
    flask init-db                    # base vide ; demande le mot de passe de démonstration
    flask create-admin
    flask run

Comptes de démonstration : client, conducteur, controleur, agent.
L'administrateur est celui défini par ADMIN_LOGIN dans .env.

Tests : `python -m unittest discover -s tests -v`
Render : build `pip install -r requirements.txt`, start `gunicorn wsgi:app`.
