INSERT INTO LIGNE VALUES (1,'B1','Guédiawaye - Petersen omnibus','OMNIBUS','06:00','22:00',10),
 (2,'B2','Guédiawaye - Petersen semi-express','SEMI_EXPRESS','06:30','21:00',15);
INSERT INTO STATION VALUES (1,'Préfecture de Guédiawaye','Guédiawaye',3,14.7760,-17.3940,1),
 (2,'Golf Sud','Guédiawaye',3,14.7710,-17.4100,0),(3,'Dalal Jamm','Guédiawaye',3,14.7680,-17.4200,0),
 (4,'Parcelles Assainies','Parcelles Assainies',2,14.7610,-17.4370,0),(5,'Grand Médine','Patte d’Oie',2,14.7480,-17.4480,1),
 (6,'Liberté 6','Sicap-Liberté',2,14.7300,-17.4560,0),(7,'Sacré-Cœur','Mermoz-Sacré-Cœur',2,14.7200,-17.4620,0),
 (8,'Dial Diop','Grand Dakar',1,14.7000,-17.4520,0),(9,'Place de la Nation','Dakar-Plateau',1,14.6930,-17.4480,0),
 (10,'Papa Guèye Fall (Petersen)','Dakar-Plateau',1,14.6740,-17.4380,1);
INSERT INTO ARRET VALUES (1,1,1),(1,2,2),(1,3,3),(1,4,4),(1,5,5),(1,6,6),(1,7,7),(1,8,8),(1,9,9),(1,10,10),
 (2,1,1),(2,2,5),(2,3,7),(2,4,9),(2,5,10);
INSERT INTO MODELE_BUS VALUES (1,'CRRC','Articulé 18 m',150,563),(2,'Yutong','Standard 12 m',90,350),(3,'BYD','Articulé 18 m',140,480);
INSERT INTO BUS VALUES (1,'BRT-001','AA-101-AA','2024-01-15','EN_SERVICE',1),(2,'BRT-002','AA-102-AA','2024-01-15','EN_SERVICE',1),
 (3,'BRT-003','AA-103-AA','2024-03-01','EN_SERVICE',2),(4,'BRT-004','AA-104-AA','2024-03-01','EN_MAINTENANCE',3),
 (5,'BRT-005','AA-105-AA','2024-06-10','HORS_SERVICE',2);
INSERT INTO CONDUCTEUR VALUES (1,'CND-0001','Diop','Moussa','+221770000001','2023-09-01','D'),
 (2,'CND-0002','Ndiaye','Awa','+221760000002','2023-10-01','D'),(3,'CND-0003','Sarr','Ibrahima','+221780000003','2024-02-01','D');
INSERT INTO CONTROLEUR VALUES (1,'CTR-0001','Fall','Fatou','2023-11-01');
INSERT INTO AGENT_MAINTENANCE VALUES (1,'AGM-0001','Ba','Ousmane','2023-08-15');
INSERT INTO USAGER VALUES (1,'Sow','Aminata','2004-05-12','+221750000004','CNI');
INSERT INTO SUPPORT VALUES (1,'CSC','2026-12-01',1);
INSERT INTO PRODUIT_TARIFAIRE VALUES (1,'Ticket','TOUTES_ZONES',1,60,500,0),(2,'Carnet 10 voyages','TOUTES_ZONES',10,43200,4500,0),
 (3,'Abonnement 30 jours','TOUTES_ZONES',NULL,43200,20000,0),(4,'Abonnement moins de 25 ans','TOUTES_ZONES',NULL,43200,12000,1);
INSERT INTO UTILISATEUR (login,mot_de_passe_hash,role,id_usager,id_conducteur,id_controleur,id_agent) VALUES
 ('client','!','CLIENT',1,NULL,NULL,NULL),('conducteur','!','CONDUCTEUR',NULL,1,NULL,NULL),
 ('controleur','!','CONTROLEUR',NULL,NULL,1,NULL),('agent','!','AGENT_MAINTENANCE',NULL,NULL,NULL,1)
