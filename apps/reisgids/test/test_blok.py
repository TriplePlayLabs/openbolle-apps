"""Tests zonder netwerk: het scherm van de Reisgids-app op Bolle. Draaien: python3 -m unittest discover -s test"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plugin

PLEKKEN = {"query": {"pages": [
    {"pageid": 42, "title": "Dom van Utrecht", "length": 90000, "description": "kerk", "coordinates": [{"lat": 52.0909, "lon": 5.1214}]},
    {"title": "Zadelstraat 19", "length": 99999, "coordinates": [{"lat": 52.09, "lon": 5.12}]},
    {"title": "Kasteel de Haar", "length": 50000, "coordinates": [{"lat": 52.1214, "lon": 4.9844}]},
    {"title": "Utrecht (stad)", "length": 120000, "coordinates": [{"lat": 52.09, "lon": 5.11}]}]}}

class Blok(unittest.TestCase):
    def setUp(self): self.oud = plugin.api
    def tearDown(self): plugin.api = self.oud
    def blok(self, antwoord, ctx={"locatie": {"lat": 52.09, "lon": 5.12}}):
        plugin.api = lambda **q: antwoord
        return plugin.blok(ctx, "buurt")

    def test_kaarten_zoals_het_nieuws(self):
        b = self.blok(PLEKKEN)
        self.assertEqual(b["soort"], "kaarten")
        self.assertEqual(b["waarde"], "")
        self.assertNotIn("meter", b)
        dom = dict(b["kaarten"][1]); naar = dom.pop("naar")
        self.assertEqual(dom, {"titel": "Dom van Utrecht", "tekst": "dichtbij · kerk", "bron": "Wikipedia, CC BY-SA 4.0",
                               "knop": {"tekst": "Vertel", "actie": "vertel-42", "pictogram": "info"}})
        self.assertEqual(naar["naam"], "Dom van Utrecht")             # navigeren naar de plek
        self.assertIsInstance(naar["lat"], (int, float))
        self.assertNotIn("knop", b["kaarten"][0])                 # zonder pageid geen knop
        self.assertEqual([k["titel"] for k in b["kaarten"]], ["Utrecht (stad)", "Dom van Utrecht", "Kasteel de Haar"])
        for k in b["kaarten"]: self.assertTrue(len(k["titel"]) <= 60 and len(k.get("tekst", "")) <= 70 and len(k["bron"]) <= 24)
        self.assertEqual(b["regels"], ["Utrecht (stad) · dichtbij", "Dom van Utrecht · dichtbij", "Kasteel de Haar · 10 km",
                                       "Bron: Wikipedia (CC BY-SA 4.0), https://nl.wikipedia.org"])
        self.assertLessEqual(len(b["regels"]), 5)

    def test_niets_en_geen_gps(self):
        b = self.blok({"query": {"pages": []}})
        self.assertEqual(b["regels"], ["Niets bekends binnen 5 km", "Bron: Wikipedia"])
        self.assertEqual(b["kaarten"], [{"titel": "Niets bekends binnen 5 km", "tekst": "Bron: Wikipedia"}])
        self.assertEqual(self.blok(PLEKKEN, {})["regels"], ["Geen GPS: plek onbekend"])

class Vertel(unittest.TestCase):
    def setUp(self): self.oud = plugin.api, plugin.haal
    def tearDown(self):
        plugin.api, plugin.haal = self.oud
        plugin._verhaal.clear()

    def test_vertel_en_terug(self):
        ctx = {"installatie": "ins", "locatie": {"lat": 52.09, "lon": 5.12}}
        lang = "De Domtoren is de klokkentoren van de Domkerk in Utrecht. " * 20
        plugin.api = lambda **q: {"query": {"pages": [{"pageid": 42, "title": "Dom van Utrecht"}]}} if "pageids" in q else PLEKKEN
        plugin.haal = lambda url, ttl=0: {"title": "Domtoren (Utrecht)", "extract": lang}
        self.assertEqual(plugin.actie(ctx, {"actie": "vertel-42"}), "Veeg om verder te lezen")
        b = plugin.blok(ctx, "buurt")
        self.assertEqual(b["soort"], "kaarten")
        self.assertEqual(len(b["kaarten"]), 8)
        for k in b["kaarten"]:
            self.assertLessEqual(len(k["tekst"]), 70)
            self.assertLessEqual(len(k["bron"]), 24)
            self.assertEqual(k["knop"], {"tekst": "Terug", "actie": "terug"})
        for k in b["kaarten"][:-1]: self.assertEqual(k["titel"], "Domtoren (Utrecht)")
        self.assertTrue(b["kaarten"][-2]["tekst"].endswith("…"))
        # CC BY-SA: het artikel, een link ernaar en de licentie
        self.assertEqual(b["kaarten"][-1]["titel"], "Bron")
        self.assertIn("Domtoren (Utrecht)", b["kaarten"][-1]["tekst"]); self.assertIn("CC BY-SA 4.0", b["kaarten"][-1]["tekst"])
        self.assertEqual(b["regels"][1], "Bron: Wikipedia, 'Domtoren (Utrecht)' (CC BY-SA 4.0), https://nl.wikipedia.org/wiki/Domtoren_(Utrecht)")
        self.assertLessEqual(len(b["regels"][1]), 120)
        self.assertTrue(b["kaarten"][0]["tekst"].startswith("De Domtoren is de klokkentoren"))
        self.assertEqual(plugin.actie(ctx, {"actie": "terug"}), "Plekken in de buurt")
        self.assertEqual(plugin.blok(ctx, "buurt")["kaarten"][1]["titel"], "Dom van Utrecht")
        self.assertEqual(plugin.actie(ctx, {"actie": "vertel-x"}), "Dat ken ik niet")

    def test_kort_verhaal_zonder_beletselteken(self):
        self.assertEqual(plugin.stukjes("Een korte tekst."), ["Een korte tekst."])
        self.assertEqual(plugin.stukjes(""), [])

    def test_verhaal_verloopt(self):
        plugin._verhaal["ins"] = (0, 42)
        plugin.api = lambda **q: PLEKKEN
        self.assertNotIn("knop", plugin.blok({"installatie": "ins", "locatie": {"lat": 52.09, "lon": 5.12}}, "buurt")["kaarten"][0])
        self.assertNotIn("ins", plugin._verhaal)

if __name__ == "__main__":
    unittest.main()
