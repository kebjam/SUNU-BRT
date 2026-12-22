# État (version 14)

## Fait
Schéma (20 tables), seed, connexion / déconnexion / mot de passe, verrouillage, rôles, menu complet, listes (recherche, tri, pagination), CRUD des référentiels, formats, refus de suppression expliqués, arrêts ordonnés, comptes, audit, voyages (règles 1 à 4), incidents, espace conducteur, supports, achats, validations (règles 6 à 8), espace client, borne, contrôles (9-10), maintenance (5), espaces contrôleur et agent, tableau de bord, export CSV, ECARTS_MLD.md, tests, pages À propos et Guide, README.

V8 : titre figé, menu qui garde sa position, `python -m flask demo-data`, heure de Dakar forcée.
V9 : mode clair/sombre et menu vertical/horizontal, mémorisés.
V10 : double envoi refusé (table JETON, `migrations/v10.sql`), pool corrigé, saisie conservée, limite de supports.
V11 : notifications (`migrations/v11.sql`). V12 : appeler notifier(cur, ..., role="ADMIN") à chaque nouvel avis (fait).
V12 : avis clients (`migrations/v12.sql`).
V13 : 11 graphiques avec filtre de période et définitions.
V14 : une connexion par requête, boucles supprimées, filtres par date, index (`migrations/v14.sql`), guide et À propos enrichis.

## Reste
- [P3] mode correction d’urgence, triggers.sql, portée UNE_ZONE.

## Lancement
Voir README.md (`flask run`).

## Limites connues
- Portée UNE_ZONE non contrôlée [P3].
- Non testé sur une vraie base. Coordonnées et zones du seed approximatives.
- Listes limitées à 500 lignes . FreeDB : triggers refusés.
- Si init-db échoue en cours de route, vider la base avant de relancer.
- schema.sql et seed.sql sont découpés sur « ; » : pas de point-virgule dans les textes.

## PROMPT DE REPRISE
Projet SUNU BRT (zip joint), Flask + PyMySQL, sans ORM, offre gratuite : sois économe, code dans les fichiers, 8 lignes de chat max.
- app/__init__.py : factory, commandes init-db et create-admin
- app/db.py : pool de 2, `tx()`, `query`, `execute` (requêtes paramétrées)
- app/auth.py : Flask-Login, argon2, `role_required` (ADMIN toujours admis)
- app/blueprints/__init__.py : ESPACES (menu et un Blueprint par rôle)
- app/crud.py + app/tables_meta.py : moteur générique (CRUD)
- app/services/regles.py : règles métier en fonctions pures, messages en français
- UI Bootstrap 5.3 (templates/, static/app.css, app.js) ; schéma dans schema.sql = source de vérité
- Formats : BRT-001, AA-123-AA, CND/CTR/AGM-0001, +2217XXXXXXXX (70,75,76,77,78)
- Livrer sunu_brt_vN.zip et ETAT.md à chaque lot, l'appli devant toujours se lancer.

Lot en cours : aucun (lots 1 à 6 livrés ; base FreeDB créée et app testée en local). Prochain : bonus P3 (mode correction, triggers.sql, portée UNE_ZONE).
