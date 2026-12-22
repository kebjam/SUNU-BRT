"""Un cas valide et un cas invalide par règle (fonctions pures)."""
import importlib.util
import unittest
from datetime import date, datetime as D, timedelta as T
from pathlib import Path

spec = importlib.util.spec_from_file_location("regles", Path(__file__).parents[1] / "app/services/regles.py")
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)

H = D(2026, 12, 21, 7)
M = T(minutes=5)
CRENEAU = (H, H + T(hours=1))
TICKET = [dict(horodatage_achat=H, duree_validite_min=60, nb_voyages=1)]


class TestRegles(unittest.TestCase):
    def test_1_passages(self):
        self.assertIsNone(r.erreur_passages([(1, 1, H), (1, 2, H + M)], "ALLER"))
        self.assertTrue(r.erreur_passages([(1, 1, H)], "ALLER"))
        self.assertTrue(r.erreur_passages([(1, 1, H), (2, 2, H + M)], "ALLER"))

    def test_2_ordre(self):
        self.assertIsNone(r.erreur_passages([(1, 2, H), (1, 1, H + M)], "RETOUR"))
        self.assertTrue(r.erreur_passages([(1, 1, H), (1, 2, H + M)], "RETOUR"))

    def test_3_chevauchement(self):
        self.assertIsNone(r.erreur_affectation("EN_SERVICE", CRENEAU, [(H + T(hours=1), H + T(hours=2))], []))
        self.assertTrue(r.erreur_affectation("EN_SERVICE", CRENEAU, [], [CRENEAU]))

    def test_4_bus_en_service(self):
        self.assertIsNone(r.erreur_affectation("EN_SERVICE", CRENEAU, [], []))
        self.assertTrue(r.erreur_affectation("EN_MAINTENANCE", CRENEAU, [], []))

    def test_5_interventions(self):
        self.assertIsNone(r.erreur_intervention(H, H + M, [(H + M, None)]))
        self.assertTrue(r.erreur_intervention(H + M, None, [(H, None)]))

    def test_6_sequence(self):
        self.assertIsNone(r.erreur_sequence("ENTREE", "SORTIE"))
        self.assertTrue(r.erreur_sequence(None, "SORTIE"))

    def test_7_validite(self):
        self.assertIsNotNone(r.titre_valable(TICKET, [], H + M))
        self.assertIsNone(r.titre_valable(TICKET, [H], H + M))

    def test_8_moins_de_25_ans(self):
        self.assertIsNone(r.erreur_age(True, date(2004, 1, 1), H.date()))
        self.assertTrue(r.erreur_age(True, date(1990, 1, 1), H.date()))

    def test_9_resultat(self):
        self.assertEqual(r.resultat_controle(True, TICKET, [("ENTREE", H)], H + M), "CONFORME")
        self.assertEqual(r.resultat_controle(False, [], [], H), "SANS_TITRE")

    def test_10_controleur(self):
        self.assertEqual(r.controleur_du_controle("CONTROLEUR", 1, 2), 1)
        self.assertEqual(r.controleur_du_controle("ADMIN", None, 2), 2)


    def test_limite_supports(self):
        self.assertIsNone(r.erreur_limite_supports(2))
        self.assertTrue(r.erreur_limite_supports(3))


    def test_bientot_expire(self):
        self.assertTrue(r.bientot_expire(T(minutes=10), 60))
        self.assertFalse(r.bientot_expire(T(days=10), 43200))


    def test_avis(self):
        self.assertIsNone(r.erreur_avis(5, "CONFORT", ""))
        self.assertTrue(r.erreur_avis(6, "CONFORT", ""))


    def test_periode(self):
        self.assertEqual(r.periode(None, None, H.date()), (date(2026, 11, 22), H.date()))
        self.assertEqual(r.periode("2026-12-05", "2026-12-01", H.date()), (date(2026, 12, 1), date(2026, 12, 5)))


if __name__ == "__main__":
    unittest.main()
