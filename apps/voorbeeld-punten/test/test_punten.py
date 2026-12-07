"""Tests zonder netwerk: de proefpunten. Draaien: python3 -m unittest discover -s test"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plugin

VAK = {"lat": 52.05, "lon": 5.1, "graden": 0.05}
GEBIED = {"zuid": 52.0, "west": 5.05, "noord": 52.15, "oost": 5.2}
UTRECHT = [("Utrecht", 52.0907, 5.1214)]

class Punten(unittest.TestCase):
    def test_van_elke_soort_een_rond_het_anker(self):
        p = plugin.punten(VAK, GEBIED, UTRECHT, False)
        self.assertEqual(sorted(x["soort"] for x in p), ["afsluiting", "controle", "gevaar", "parkeren", "plek"])
        for x in p:
            self.assertRegex(x["id"], r"^[A-Za-z0-9_.-]{1,24}$")
            self.assertTrue(1 <= x["geldig_s"] <= 86400 and len(x["titel"]) <= 20 and len(x["tekst"]) <= 70)
            self.assertTrue(GEBIED["zuid"] <= x["lat"] <= GEBIED["noord"] and GEBIED["west"] <= x["lon"] <= GEBIED["oost"])
        c = next(x for x in p if x["soort"] == "controle")
        self.assertEqual(c["richting"], 180)
        self.assertAlmostEqual((c["lat"] - 52.0907) * 111320, 600, delta=2)

    def test_overal_geeft_ook_het_midden_van_het_vak(self):
        p = plugin.punten(VAK, GEBIED, UTRECHT, True)
        self.assertEqual(len(p), 10)
        self.assertEqual(len({x["id"] for x in p}), 10)
        self.assertEqual(len(plugin.punten({"lat": 51.0, "lon": 4.0}, {"zuid": 50.95, "west": 3.95, "noord": 51.1, "oost": 4.1}, UTRECHT, True)), 5)

    def test_buiten_het_gebied_niets_en_onzin_geeft_leeg(self):
        ver = {"zuid": 53.0, "west": 6.0, "noord": 53.15, "oost": 6.15}
        self.assertEqual(plugin.punten({"lat": 53.05, "lon": 6.05}, ver, UTRECHT, False), [])
        for vak, gebied in (({}, {}), ({"lat": "x", "lon": 1}, GEBIED), (VAK, {"zuid": None})):
            self.assertEqual(plugin.punten(vak, gebied, UTRECHT, True), [])

    def test_plekken_json(self):
        ankers, overal = plugin.lees_plekken()
        self.assertTrue(ankers and isinstance(overal, bool))
        self.assertEqual(plugin.lees_plekken("/bestaat/niet.json"), ([], True))

if __name__ == "__main__":
    unittest.main()
