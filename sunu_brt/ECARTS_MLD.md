# Écarts par rapport au MLD (référence : section 4 du cahier des charges, PDF non fourni)
- `UTILISATEUR` ajoutée : connexion, rôles, verrouillage.
- `AGENT_MAINTENANCE` ajoutée : personne liée au rôle de maintenance.
- `INCIDENT` ajoutée : signalements des conducteurs.
- `JOURNAL_AUDIT` ajoutée : traçabilité des actions.
- `INTERVENTION.id_agent` (NULL) ajoutée : savoir quel agent a créé l'intervention.
- Contrôle pendant un trajet : l'entrée en cours n'est pas décomptée, sinon un ticket unique serait jugé non valable.
- Triggers absents : FreeDB les refuse (erreur 1419). Les règles sont appliquées par l'application.
- Non faits [P3] : portée UNE_ZONE, mode correction d'urgence.
