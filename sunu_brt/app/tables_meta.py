"""Métadonnées du moteur CRUD : table -> (colonnes "nom:Libellé", tri)."""

TABLES = {
    "LIGNE": ("code_ligne:Code,nom_ligne:Nom,type_service:Service,heure_debut:Début,heure_fin:Fin,intervalle_min:Intervalle (min)", "code_ligne"),
    "STATION": ("nom_station:Station,commune:Commune,numero_zone:Zone,latitude:Latitude,longitude:Longitude,est_pole_echange:Pôle d’échange", "nom_station"),
    "ARRET": ("id_ligne:Ligne,ordre_station:Ordre,id_station:Station", "id_ligne,ordre_station"),
    "MODELE_BUS": ("constructeur:Constructeur,libelle_modele:Modèle,capacite_places:Places,capacite_batterie_kwh:Batterie (kWh)", "constructeur"),
    "BUS": ("numero_parc:N° parc,immatriculation:Immatriculation,id_modele:Modèle,date_mise_service:Mise en service,statut:Statut", "numero_parc"),
    "INTERVENTION": ("id_bus:Bus,type_intervention:Type,date_debut:Début,date_fin:Fin,cout_fcfa:Coût (FCFA),description:Description", "date_debut DESC"),
    "CONDUCTEUR": ("matricule:Matricule,nom:Nom,prenom:Prénom,telephone:Téléphone,date_embauche:Embauche,categorie_permis:Permis", "matricule"),
    "CONTROLEUR": ("matricule:Matricule,nom:Nom,prenom:Prénom,date_embauche:Embauche", "matricule"),
    "AGENT_MAINTENANCE": ("matricule:Matricule,nom:Nom,prenom:Prénom,date_embauche:Embauche", "matricule"),
    "VOYAGE": ("id_voyage:N°,date_voyage:Date,sens:Sens,id_bus:Bus,id_conducteur:Conducteur", "date_voyage DESC"),
    "INCIDENT": ("horodatage:Date,id_voyage:Voyage,gravite:Gravité,statut:Statut,description:Description", "horodatage DESC"),
    "USAGER": ("nom:Nom,prenom:Prénom,date_naissance:Naissance,telephone:Téléphone,type_piece:Pièce", "nom"),
    "SUPPORT": ("id_support:N°,type_support:Type,date_emission:Émission,id_usager:Usager", "id_support DESC"),
    "PRODUIT_TARIFAIRE": ("libelle:Produit,portee:Portée,nb_voyages:Voyages,duree_validite_min:Durée (min),prix_fcfa:Prix (FCFA),reserve_moins_25_ans:Moins de 25 ans", "prix_fcfa"),
    "ACHAT": ("horodatage_achat:Date,id_support:Support,id_produit:Produit,canal_vente:Canal,moyen_paiement:Paiement,montant_fcfa:Montant (FCFA)", "horodatage_achat DESC"),
    "VALIDATION": ("horodatage_validation:Date,id_support:Support,id_station:Station,type_validation:Type", "horodatage_validation DESC"),
    "CONTROLE": ("horodatage_controle:Date,id_controleur:Contrôleur,id_voyage:Voyage,id_support:Support,resultat:Résultat,montant_amende_fcfa:Amende (FCFA)", "horodatage_controle DESC"),
    "UTILISATEUR": ("login:Identifiant,role:Rôle,actif:Actif,derniere_connexion:Dernière connexion", "login"),
    "JOURNAL_AUDIT": ("horodatage:Date,id_utilisateur:Compte,action:Action,table_cible:Table,id_cible:Cible,details_json:Détails", "horodatage DESC"),
}

# colonne clé étrangère -> (table référencée, expression affichée)
FK = {
    "id_ligne": ("LIGNE", "r.code_ligne"),
    "id_station": ("STATION", "r.nom_station"),
    "id_modele": ("MODELE_BUS", "CONCAT(r.constructeur,' ',r.libelle_modele)"),
    "id_bus": ("BUS", "r.numero_parc"),
    "id_conducteur": ("CONDUCTEUR", "CONCAT(r.prenom,' ',r.nom)"),
    "id_controleur": ("CONTROLEUR", "CONCAT(r.prenom,' ',r.nom)"),
    "id_usager": ("USAGER", "CONCAT(r.prenom,' ',r.nom)"),
    "id_produit": ("PRODUIT_TARIFAIRE", "r.libelle"),
    "id_utilisateur": ("UTILISATEUR", "r.login"),
}

# tables modifiables par le moteur
EDITABLES = {"LIGNE", "STATION", "MODELE_BUS", "BUS", "CONDUCTEUR", "CONTROLEUR", "AGENT_MAINTENANCE",
             "USAGER", "PRODUIT_TARIFAIRE", "SUPPORT"}
# type des champs (défaut : texte). Le suffixe "?" rend le champ facultatif.
TYPES = {"heure_debut": "time", "heure_fin": "time", "intervalle_min": "int", "numero_zone": "int",
         "latitude": "decimal?", "longitude": "decimal?", "est_pole_echange": "bool", "capacite_places": "int",
         "capacite_batterie_kwh": "decimal", "date_mise_service": "date", "date_embauche": "date",
         "date_naissance": "date", "telephone": "text?", "nb_voyages": "int?", "duree_validite_min": "int",
         "prix_fcfa": "int", "reserve_moins_25_ans": "bool", "id_modele": "fk", "type_support": "text", "date_emission": "date", "id_usager": "fk?"}
ENUMS = {"type_service": ["OMNIBUS", "SEMI_EXPRESS", "EXPRESS"],
         "statut": ["EN_SERVICE", "EN_MAINTENANCE", "HORS_SERVICE"],
         "type_piece": ["CNI", "PASSEPORT"], "type_support": ["BSC", "CSC", "M_TICKET"], "portee": ["UNE_ZONE", "TOUTES_ZONES"]}
MINIMUM = {"intervalle_min": 1, "numero_zone": 1, "capacite_places": 1, "capacite_batterie_kwh": 1,
           "nb_voyages": 1, "duree_validite_min": 1, "prix_fcfa": 0}
# table -> [(table dépendante, colonne, nom)]
DEPENDANTS = {
    "SUPPORT": [("ACHAT", "id_support", "achat(s)"), ("VALIDATION", "id_support", "validation(s)"),
                ("CONTROLE", "id_support", "contrôle(s)")],
    "LIGNE": [("PASSAGE", "id_ligne", "passage(s)")],
    "STATION": [("ARRET", "id_station", "arrêt(s) de ligne"), ("VALIDATION", "id_station", "validation(s)")],
    "MODELE_BUS": [("BUS", "id_modele", "bus")],
    "BUS": [("VOYAGE", "id_bus", "voyage(s)"), ("INTERVENTION", "id_bus", "intervention(s)")],
    "CONDUCTEUR": [("VOYAGE", "id_conducteur", "voyage(s)"), ("UTILISATEUR", "id_conducteur", "compte(s)")],
    "CONTROLEUR": [("CONTROLE", "id_controleur", "contrôle(s)"), ("UTILISATEUR", "id_controleur", "compte(s)")],
    "AGENT_MAINTENANCE": [("INTERVENTION", "id_agent", "intervention(s)"), ("UTILISATEUR", "id_agent", "compte(s)")],
    "USAGER": [("UTILISATEUR", "id_usager", "compte(s)")],
    "PRODUIT_TARIFAIRE": [("ACHAT", "id_produit", "achat(s)")],
}
