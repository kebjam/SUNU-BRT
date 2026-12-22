CREATE TABLE LIGNE (id_ligne INT AUTO_INCREMENT PRIMARY KEY, code_ligne VARCHAR(10) NOT NULL UNIQUE, nom_ligne VARCHAR(100) NOT NULL,
  type_service ENUM('OMNIBUS','SEMI_EXPRESS','EXPRESS') NOT NULL, heure_debut TIME NOT NULL, heure_fin TIME NOT NULL,
  intervalle_min INT NOT NULL, CHECK (heure_fin > heure_debut), CHECK (intervalle_min > 0)) ENGINE=InnoDB;
CREATE TABLE STATION (id_station INT AUTO_INCREMENT PRIMARY KEY, nom_station VARCHAR(100) NOT NULL UNIQUE, commune VARCHAR(80) NOT NULL,
  numero_zone INT NOT NULL, latitude DECIMAL(9,6), longitude DECIMAL(9,6), est_pole_echange BOOLEAN NOT NULL DEFAULT 0) ENGINE=InnoDB;
CREATE TABLE ARRET (id_ligne INT NOT NULL, ordre_station INT NOT NULL, id_station INT NOT NULL,
  PRIMARY KEY (id_ligne, ordre_station), UNIQUE (id_ligne, id_station),
  FOREIGN KEY (id_ligne) REFERENCES LIGNE(id_ligne) ON DELETE CASCADE,
  FOREIGN KEY (id_station) REFERENCES STATION(id_station)) ENGINE=InnoDB;
CREATE TABLE MODELE_BUS (id_modele INT AUTO_INCREMENT PRIMARY KEY, constructeur VARCHAR(60) NOT NULL, libelle_modele VARCHAR(60) NOT NULL,
  capacite_places INT NOT NULL, capacite_batterie_kwh DECIMAL(7,1) NOT NULL) ENGINE=InnoDB;
CREATE TABLE BUS (id_bus INT AUTO_INCREMENT PRIMARY KEY, numero_parc VARCHAR(10) NOT NULL UNIQUE, immatriculation VARCHAR(12) NOT NULL UNIQUE,
  date_mise_service DATE NOT NULL, statut ENUM('EN_SERVICE','EN_MAINTENANCE','HORS_SERVICE') NOT NULL, id_modele INT NOT NULL,
  FOREIGN KEY (id_modele) REFERENCES MODELE_BUS(id_modele)) ENGINE=InnoDB;
CREATE TABLE CONDUCTEUR (id_conducteur INT AUTO_INCREMENT PRIMARY KEY, matricule VARCHAR(10) NOT NULL UNIQUE, nom VARCHAR(60) NOT NULL,
  prenom VARCHAR(60) NOT NULL, telephone VARCHAR(13), date_embauche DATE NOT NULL, categorie_permis VARCHAR(10) NOT NULL) ENGINE=InnoDB;
CREATE TABLE VOYAGE (id_voyage INT AUTO_INCREMENT PRIMARY KEY, date_voyage DATE NOT NULL, sens ENUM('ALLER','RETOUR') NOT NULL,
  id_bus INT NOT NULL, id_conducteur INT NOT NULL,
  FOREIGN KEY (id_bus) REFERENCES BUS(id_bus), FOREIGN KEY (id_conducteur) REFERENCES CONDUCTEUR(id_conducteur)) ENGINE=InnoDB;
CREATE TABLE PASSAGE (id_voyage INT NOT NULL, id_ligne INT NOT NULL, ordre_station INT NOT NULL,
  heure_passage_prevue DATETIME NOT NULL, heure_passage_reelle DATETIME NULL,
  PRIMARY KEY (id_voyage, id_ligne, ordre_station),
  FOREIGN KEY (id_voyage) REFERENCES VOYAGE(id_voyage) ON DELETE CASCADE,
  FOREIGN KEY (id_ligne, ordre_station) REFERENCES ARRET(id_ligne, ordre_station)) ENGINE=InnoDB;
CREATE TABLE AGENT_MAINTENANCE (id_agent INT AUTO_INCREMENT PRIMARY KEY, matricule VARCHAR(10) NOT NULL UNIQUE, nom VARCHAR(60) NOT NULL,
  prenom VARCHAR(60) NOT NULL, date_embauche DATE NOT NULL) ENGINE=InnoDB;
CREATE TABLE INTERVENTION (id_intervention INT AUTO_INCREMENT PRIMARY KEY, type_intervention ENUM('PREVENTIVE','CORRECTIVE') NOT NULL,
  date_debut DATETIME NOT NULL, date_fin DATETIME NULL, cout_fcfa INT NOT NULL DEFAULT 0, description TEXT, id_bus INT NOT NULL, id_agent INT NULL,
  CHECK (date_fin IS NULL OR date_fin >= date_debut), CHECK (cout_fcfa >= 0),
  FOREIGN KEY (id_bus) REFERENCES BUS(id_bus), FOREIGN KEY (id_agent) REFERENCES AGENT_MAINTENANCE(id_agent)) ENGINE=InnoDB;
CREATE TABLE USAGER (id_usager INT AUTO_INCREMENT PRIMARY KEY, nom VARCHAR(60) NOT NULL, prenom VARCHAR(60) NOT NULL,
  date_naissance DATE NOT NULL, telephone VARCHAR(13), type_piece ENUM('CNI','PASSEPORT') NOT NULL) ENGINE=InnoDB;
CREATE TABLE SUPPORT (id_support INT AUTO_INCREMENT PRIMARY KEY, type_support ENUM('BSC','CSC','M_TICKET') NOT NULL,
  date_emission DATE NOT NULL, id_usager INT NULL,
  FOREIGN KEY (id_usager) REFERENCES USAGER(id_usager) ON DELETE SET NULL) ENGINE=InnoDB;
CREATE TABLE PRODUIT_TARIFAIRE (id_produit INT AUTO_INCREMENT PRIMARY KEY, libelle VARCHAR(80) NOT NULL,
  portee ENUM('UNE_ZONE','TOUTES_ZONES') NOT NULL, nb_voyages INT NULL, duree_validite_min INT NOT NULL, prix_fcfa INT NOT NULL,
  reserve_moins_25_ans BOOLEAN NOT NULL DEFAULT 0,
  CHECK (nb_voyages IS NULL OR nb_voyages > 0), CHECK (duree_validite_min > 0), CHECK (prix_fcfa >= 0)) ENGINE=InnoDB;
CREATE TABLE ACHAT (id_achat INT AUTO_INCREMENT PRIMARY KEY, horodatage_achat DATETIME NOT NULL,
  canal_vente ENUM('GUICHET','AGENCE','DEPOSITAIRE','APPLICATION','SITE_WEB') NOT NULL,
  moyen_paiement ENUM('ESPECES','CARTE_BANCAIRE','MOBILE_MONEY') NOT NULL, montant_fcfa INT NOT NULL,
  id_support INT NOT NULL, id_produit INT NOT NULL, CHECK (montant_fcfa >= 0),
  FOREIGN KEY (id_support) REFERENCES SUPPORT(id_support), FOREIGN KEY (id_produit) REFERENCES PRODUIT_TARIFAIRE(id_produit)) ENGINE=InnoDB;
CREATE TABLE VALIDATION (id_validation INT AUTO_INCREMENT PRIMARY KEY, horodatage_validation DATETIME NOT NULL,
  type_validation ENUM('ENTREE','SORTIE') NOT NULL, id_support INT NOT NULL, id_station INT NOT NULL,
  FOREIGN KEY (id_support) REFERENCES SUPPORT(id_support), FOREIGN KEY (id_station) REFERENCES STATION(id_station)) ENGINE=InnoDB;
CREATE TABLE CONTROLEUR (id_controleur INT AUTO_INCREMENT PRIMARY KEY, matricule VARCHAR(10) NOT NULL UNIQUE, nom VARCHAR(60) NOT NULL,
  prenom VARCHAR(60) NOT NULL, date_embauche DATE NOT NULL) ENGINE=InnoDB;
CREATE TABLE CONTROLE (id_controle INT AUTO_INCREMENT PRIMARY KEY, horodatage_controle DATETIME NOT NULL,
  resultat ENUM('CONFORME','SANS_TITRE','TITRE_NON_VALABLE','NON_VALIDE') NOT NULL, montant_amende_fcfa INT NULL,
  id_controleur INT NOT NULL, id_voyage INT NOT NULL, id_support INT NULL,
  CHECK (montant_amende_fcfa IS NULL OR (resultat <> 'CONFORME' AND montant_amende_fcfa >= 0)),
  CHECK ((id_support IS NULL) = (resultat = 'SANS_TITRE')),
  FOREIGN KEY (id_controleur) REFERENCES CONTROLEUR(id_controleur), FOREIGN KEY (id_voyage) REFERENCES VOYAGE(id_voyage),
  FOREIGN KEY (id_support) REFERENCES SUPPORT(id_support)) ENGINE=InnoDB;
CREATE TABLE UTILISATEUR (id_utilisateur INT AUTO_INCREMENT PRIMARY KEY, login VARCHAR(60) NOT NULL UNIQUE,
  mot_de_passe_hash VARCHAR(255) NOT NULL, role ENUM('CLIENT','CONDUCTEUR','CONTROLEUR','AGENT_MAINTENANCE','ADMIN') NOT NULL,
  actif BOOLEAN NOT NULL DEFAULT 1, doit_changer_mdp BOOLEAN NOT NULL DEFAULT 0, est_proprietaire BOOLEAN NOT NULL DEFAULT 0,
  tentatives_echec INT NOT NULL DEFAULT 0, verrouille_jusqua DATETIME NULL, derniere_connexion DATETIME NULL,
  id_usager INT NULL, id_conducteur INT NULL, id_controleur INT NULL, id_agent INT NULL,
  CHECK ((id_usager IS NULL OR role='CLIENT') AND (id_conducteur IS NULL OR role='CONDUCTEUR')
    AND (id_controleur IS NULL OR role='CONTROLEUR') AND (id_agent IS NULL OR role='AGENT_MAINTENANCE')
    AND (role='ADMIN' OR COALESCE(id_usager,id_conducteur,id_controleur,id_agent) IS NOT NULL)),
  FOREIGN KEY (id_usager) REFERENCES USAGER(id_usager), FOREIGN KEY (id_conducteur) REFERENCES CONDUCTEUR(id_conducteur),
  FOREIGN KEY (id_controleur) REFERENCES CONTROLEUR(id_controleur), FOREIGN KEY (id_agent) REFERENCES AGENT_MAINTENANCE(id_agent)) ENGINE=InnoDB;
CREATE TABLE INCIDENT (id_incident INT AUTO_INCREMENT PRIMARY KEY, horodatage DATETIME NOT NULL, description TEXT NOT NULL,
  gravite ENUM('BASSE','MOYENNE','HAUTE','CRITIQUE') NOT NULL, statut ENUM('OUVERT','EN_COURS','RESOLU','CLOS') NOT NULL DEFAULT 'OUVERT',
  id_voyage INT NOT NULL, id_utilisateur INT NOT NULL,
  FOREIGN KEY (id_voyage) REFERENCES VOYAGE(id_voyage), FOREIGN KEY (id_utilisateur) REFERENCES UTILISATEUR(id_utilisateur)) ENGINE=InnoDB;
CREATE TABLE JOURNAL_AUDIT (id_audit INT AUTO_INCREMENT PRIMARY KEY, horodatage DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  id_utilisateur INT NOT NULL, action VARCHAR(60) NOT NULL, table_cible VARCHAR(40), id_cible VARCHAR(40), details_json TEXT,
  FOREIGN KEY (id_utilisateur) REFERENCES UTILISATEUR(id_utilisateur)) ENGINE=InnoDB
;
CREATE TABLE IF NOT EXISTS JETON (jeton VARCHAR(64) PRIMARY KEY, cree_le DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP) ENGINE=InnoDB
;
CREATE TABLE IF NOT EXISTS NOTIFICATION (id_notification INT AUTO_INCREMENT PRIMARY KEY, id_utilisateur INT NOT NULL,
  horodatage DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, message VARCHAR(255) NOT NULL, cle VARCHAR(80) NULL,
  lue BOOLEAN NOT NULL DEFAULT 0, UNIQUE (id_utilisateur, cle), INDEX (id_utilisateur, lue),
  FOREIGN KEY (id_utilisateur) REFERENCES UTILISATEUR(id_utilisateur) ON DELETE CASCADE) ENGINE=InnoDB
;
CREATE TABLE IF NOT EXISTS AVIS (id_avis INT AUTO_INCREMENT PRIMARY KEY, horodatage DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  note INT NOT NULL, critere ENUM('PONCTUALITE','CONFORT','PROPRETE','SECURITE','ACCUEIL') NOT NULL,
  commentaire VARCHAR(500) NULL, id_validation INT NOT NULL, UNIQUE (id_validation, critere), CHECK (note BETWEEN 1 AND 5),
  FOREIGN KEY (id_validation) REFERENCES VALIDATION(id_validation)) ENGINE=InnoDB
;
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
