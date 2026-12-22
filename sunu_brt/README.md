# SUNU BRT

Projet Base de données 1, **Groupe 2** : Mamadou Moussa DIALLO, Jackson KEBJAM, Serigne Ndame LO.

Application web de gestion d'un réseau BRT : Flask, PyMySQL, MySQL (FreeDB), Bootstrap, Chart.js.

## Fonctionnalités
- Administrateur : tableau de bord, réseau, flotte, personnel, voyages, incidents, billetterie, comptes, audit, export CSV.
- Client : supports, achat de titres, historique, lignes.
- Conducteur : voyages du jour, arrivées, incidents.
- Contrôleur : vérification de titre et contrôles.
- Agent de maintenance : flotte et interventions.

## Installation locale
    pip install -r requirements.txt
    cp .env.example .env        # Windows : copy ; puis remplir
    python check_freedb.py

Base vide : importer `sunu_brt_freedb.sql` (fourni à part) dans phpMyAdmin, **ou** lancer `python -m flask init-db`.

    python -m flask create-admin
    python -m flask run         # http://127.0.0.1:5000

## Configuration (.env, à ne jamais publier)
`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY`, `ADMIN_LOGIN`, `ADMIN_PASSWORD`.

## Déploiement sur Render
- Build : `pip install -r requirements.txt`
- Start : `gunicorn wsgi:app`
- Variables : les cinq `DB_*`, `SECRET_KEY` et `PYTHON_VERSION` (ex. 3.11.9).

## Organisation
- `app/services/` : règles (`regles.py`) et écrans métier.
- `app/crud.py`, `app/tables_meta.py` : moteur CRUD générique.
- `schema.sql`, `seed.sql` : structure et données d'exemple.
- `ECARTS_MLD.md` : écarts avec le modèle logique.

## Tests
    python -m unittest discover -s tests -v

## Limites
Paiements simulés, restriction par zone et mode de correction non réalisés, triggers refusés par FreeDB.

## Démonstration
`python -m flask demo-data` charge des données du jour dans la base configurée dans `.env` (FreeDB compris).
