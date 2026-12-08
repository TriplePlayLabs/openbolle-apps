"""Vanzelf bijhouden: een rit begint bij wegrijden en stopt na 5 minuten stilstaan. Draaien: python3 -m unittest discover -s test"""
import unittest
from hulp import Basis
from km import auto, loopt

RIT = [(52.09, 5.12, False), (52.10, 5.16, True), (52.12, 5.25, True), (52.16, 5.39, True), (52.16, 5.39, False)]

class Vanzelf(Basis):
    def test_rit_begint_en_stopt(self):
        self.rijd(RIT)
        l = self.o.staat["loopt"]
        self.assertEqual((l["s"], l["hoe"]), ("z", "a"))
        self.assertGreater(l["g"], 15)
        einde_rijden = l["lb"]
        self.klok(self.t + auto.STOP_S + 10)
        self.blok(rijdt=False, locatie={"lat": 52.16, "lon": 5.39})
        r, = self.o.ritten()
        self.assertNotIn("loopt", self.o.staat)
        self.assertEqual((r[3], r[10], r[2]), ("z", "a", einde_rijden))   # eindtijd = laatste keer rijdend
        self.assertTrue(15 <= r[4] <= 25, r)                                # hemelsbreed Utrecht-Amersfoort ca. 20 km

    def test_stoplicht_breekt_niet_af(self):
        self.rijd(RIT[:3] + [(52.12, 5.25, False), (52.16, 5.39, True)], stap=120)
        self.assertIn("loopt", self.o.staat)
        self.assertEqual(self.o.ritten(), [])

    def test_standaard_prive(self):
        self.INST = {"situatie": "eigen", "standaard": "prive"}
        self.rijd(RIT[:2])
        self.assertEqual(self.o.staat["loopt"]["s"], "p")

    def test_uit_geen_rit(self):
        self.INST = {"situatie": "zaak", "automatisch": False}
        self.rijd(RIT)
        self.assertNotIn("loopt", self.o.staat)

    def test_zonder_rit_status_niets(self):
        self.klok(self.t + 10)
        c = self.ctx(locatie={"lat": 52.1, "lon": 5.2}); c.pop("rijdt")
        import plugin; plugin.blok_kilometers(c)
        self.assertNotIn("loopt", self.o.staat)

    def test_bijna_niets_is_geen_rit(self):
        self.rijd([(52.09, 5.12, True), (52.09, 5.12, False)])
        self.klok(self.t + auto.STOP_S + 10)
        self.blok(rijdt=False, locatie={"lat": 52.09, "lon": 5.12})
        self.assertEqual(self.o.ritten(), [])
        self.assertNotIn("loopt", self.o.staat)

    def test_vertrek_van_de_parkeerplek(self):
        """Het stuk van de plek waar hij stilstond tot de eerste plek tijdens het rijden telt mee, en thuis wordt herkend."""
        self.tik("plek-thuis", locatie={"lat": 52.09, "lon": 5.12}); self.tik("terug")
        self.rijd([(52.09, 5.12, False), (52.11, 5.15, True)])
        l = self.o.staat["loopt"]
        self.assertEqual(l["va"], "thuis")
        self.assertGreater(l["g"], 2)
        self.assertNotIn("rust", self.o.staat)

    def test_telefoon_ver_weg_telt_niet_als_vertrek(self):
        self.rijd([(51.44, 5.47, False), (52.11, 5.15, True)])          # stilstand in Eindhoven, rijden bij Utrecht
        self.assertEqual(self.o.staat["loopt"]["g"], 0)

    def test_gat_zonder_verbinding_rijdt_door(self):
        self.rijd(RIT[1:3])
        self.klok(self.t + 900)                                        # een kwartier niets, nu ver verderop
        self.blok(rijdt=True, locatie={"lat": 52.25, "lon": 5.60})
        self.assertEqual(self.o.ritten(), [])
        self.assertGreater(self.o.staat["loopt"]["g"], 20)

    def test_volgende_ochtend_nieuwe_rit(self):
        self.rijd(RIT[:4])
        self.klok(self.t + 12 * 3600)                                  # 's nachts uit, weer weg van dezelfde plek
        self.blok(rijdt=True, locatie={"lat": 52.16, "lon": 5.39})
        self.assertEqual(len(self.o.ritten()), 1)
        self.assertEqual(self.o.staat["loopt"]["g"], 0)

    def test_rijdend_gaan_schermen_dicht(self):
        self.tik("plekken")
        self.rijd(RIT[1:2])
        self.assertNotIn("zicht", self.o.staat)
        b = self.blok(rijdt=True, locatie={"lat": 52.10, "lon": 5.16})
        self.assertEqual(b["titel"], "Zakelijke rit")

if __name__ == "__main__":
    unittest.main()
