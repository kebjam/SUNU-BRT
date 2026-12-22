CREATE INDEX ix_validation_support ON VALIDATION (id_support, horodatage_validation);
CREATE INDEX ix_validation_date ON VALIDATION (horodatage_validation);
CREATE INDEX ix_achat_support ON ACHAT (id_support, horodatage_achat);
CREATE INDEX ix_achat_date ON ACHAT (horodatage_achat);
CREATE INDEX ix_passage_date ON PASSAGE (heure_passage_prevue);
CREATE INDEX ix_voyage_date ON VOYAGE (date_voyage);
CREATE INDEX ix_voyage_conducteur ON VOYAGE (id_conducteur, date_voyage);
CREATE INDEX ix_controle_date ON CONTROLE (horodatage_controle);
CREATE INDEX ix_incident_date ON INCIDENT (horodatage);
CREATE INDEX ix_intervention_date ON INTERVENTION (date_debut);
CREATE INDEX ix_avis_date ON AVIS (horodatage);
CREATE INDEX ix_audit_date ON JOURNAL_AUDIT (horodatage)
