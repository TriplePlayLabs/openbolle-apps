"""Tests zonder netwerk: het scherm van de Reisgids en hoe hij Wikipedia behandelt. Draaien: python3 -m unittest discover -s test"""
import os, sys, threading, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plugin

PLEKKEN = {"query": {"pages": [
    {"pageid": 42, "title": "Dom van Utrecht", "length": 90000, "description": "kerk", "coordinates": [{"lat": 52.0909, "lon": 5.1214}]},
    {"pageid": 7, "title": "Zadelstraat 19", "length": 99999, "coordinates": [{"lat": 52.09, "lon": 5.12}]},
    {"pageid": 43, "title": "Kasteel de Haar", "length": 50000, "coordinates": [{"lat": 52.1214, "lon": 5.0844}]},
    {"pageid": 44, "title": "Utrecht (stad)", "length": 120000, "coordinates": [{"lat": 52.09, "lon": 5.11}]}]}}
DOM = "De Dom van Utrecht is een kerk. Hij is heel oud. De toren is de hoogste kerktoren van Nederland. Er is veel meer. " * 3

def nep_wiki(log):
    def wiki(**q):
        log.append(q)
        if q.get("generator") == "geosearch": return PLEKKEN
        if q.get("prop") == "extracts":
            return {"query": {"pages": [{"pageid": int(i), "extract": DOM if i == "42" else ""} for i in q["pageids"].split("|")]}}
        if q.get("list") == "search": return {"query": {"search": [{"pageid": 42, "title": "Dom van Utrecht"}]}}
        raise AssertionError(q)
    return wiki

def leeg():
    for c in (plugin.PLEKKEN, plugin.UITLEG, plugin.ZOEK): c.d.clear(); c.bezig.clear()

CTX = {"installatie": "ins", "locatie": {"lat": 52.09, "lon": 5.12}}

class Blok(unittest.TestCase):
    def setUp(self): self.oud, self.log = plugin.wiki, []; plugin.wiki = nep_wiki(self.log); leeg()
    def tearDown(self): plugin.wiki = self.oud; leeg()

    def test_kaart_met_tekst_en_navigeer(self):
        b = plugin.blok(CTX, "buurt")
        self.assertEqual(b["soort"], "kaarten")
        self.assertEqual([k["titel"] for k in b["kaarten"]], ["Utrecht (stad)", "Dom van Utrecht", "Kasteel de Haar"])
        dom = b["kaarten"][1]
        self.assertEqual(dom["tekst"], "dichtbij · kerk")
        self.assertEqual(dom["bron"], "Bron: Wikipedia")
        self.assertEqual(dom["bron_url"], "https://nl.wikipedia.org/wiki/Dom_van_Utrecht")
        self.assertEqual(dom["naar"], {"lat": 52.0909, "lon": 5.1214, "naam": "Dom van Utrecht"})
        self.assertTrue(dom["uitleg"].startswith("De Dom van Utrecht is een kerk.") and dom["uitleg"].endswith("."))
        self.assertLessEqual(len(dom["uitleg"]), 400)
        self.assertNotIn("uitleg", b["kaarten"][0])                        # geen tekst op Wikipedia: dan zonder
        for k in b["kaarten"]:
            self.assertNotIn("knop", k)                                   # geen Vertel meer
            self.assertTrue(len(k["titel"]) <= 60 and len(k["tekst"]) <= 70 and len(k["bron"]) <= 24)
        self.assertEqual(b["regel"], "Utrecht · hier")         # rijdend: één regel, naam en afstand
        self.assertLessEqual(len(b["regel"]), 24)
        self.assertEqual(b["regels"][-1], "Bron: Wikipedia (CC BY-SA 4.0), https://nl.wikipedia.org")

    def test_niets_en_geen_gps(self):
        self.assertEqual(plugin.blok({}, "buurt")["kaarten"], [{"titel": "Plek onbekend", "tekst": "Nog geen GPS"}])
        self.log.clear(); plugin.wiki = lambda **q: {"query": {"pages": []}}
        self.assertEqual(plugin.blok({"locatie": {"lat": 50.0, "lon": 4.0}}, "buurt")["kaarten"][0]["titel"], "Niets bekends binnen 5 km")

    def test_gedeelde_cache(self):
        plugin.blok(CTX, "buurt")
        self.assertEqual(len(self.log), 2)                                # één zoekvraag en één vraag voor de teksten
        self.assertEqual(self.log[1]["pageids"], "44|42|43")
        plugin.blok({"installatie": "ander", "locatie": {"lat": 52.0912, "lon": 5.1213}}, "buurt")   # zelfde vakje
        self.assertEqual(len(self.log), 2)                                # andere gebruiker: niets nieuws gevraagd
        self.assertIn("vertel_over", plugin.TOOLS)
        self.assertIn("Dom van Utrecht", plugin.vertel_over(CTX, {"onderwerp": "Dom"}))
        self.assertEqual(len(self.log), 3)                                # alleen de zoekvraag; de tekst stond er al

    def test_oud_antwoord_als_wikipedia_hapert(self):
        plugin.blok(CTX, "buurt")
        for c in (plugin.PLEKKEN, plugin.UITLEG):
            for k, (t, v) in list(c.d.items()): c.d[k] = (0, v)          # alles verlopen
        def stuk(**q): raise IOError("weg")
        plugin.wiki = stuk
        self.assertEqual(plugin.blok(CTX, "buurt")["kaarten"][1]["titel"], "Dom van Utrecht")

class Samen(unittest.TestCase):
    def test_zelfde_vraag_tegelijk_is_een_verzoek(self):
        c, n = plugin.Gedeeld(60, 10), []
        def traag(ks): n.append(ks); time.sleep(0.2); return {k: k * 2 for k in ks}
        uit = []
        ts = [threading.Thread(target=lambda: uit.append(c.krijg([3], traag))) for _ in range(5)]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertEqual(len(n), 1); self.assertEqual(uit, [{3: 6}] * 5)

    def test_hooguit_max_n(self):
        c = plugin.Gedeeld(60, 3)
        for i in range(6): c.een(i, lambda: i)
        self.assertEqual(list(c.d), [3, 4, 5])

    def test_tempo(self):
        t = plugin.Tempo(per_s=2, per_uur=3, max_wacht=0.6)
        begin = time.monotonic()
        with t: pass
        with t: pass
        self.assertGreaterEqual(time.monotonic() - begin, 0.45)          # hooguit twee per seconde
        with self.assertRaises(plugin.TeDruk):                            # de derde zou te lang wachten
            t.volgende = time.monotonic() + 5
            with t: pass
        t.volgende = 0
        with t: pass
        with self.assertRaises(plugin.TeDruk):                            # plafond per uur
            with t: pass

    def test_regel_past(self):
        r = plugin.regel_van({"title": "Rijksmuseum van Oudheden en Volkenkunde", "afstand": 3.2})
        self.assertEqual(r, "Rijksmuseum · 3 km"); self.assertLessEqual(len(r), 24)
        self.assertEqual(plugin.regel_van({"title": "Dom van Utrecht", "afstand": 0.4}), "Dom van Utrecht · hier")

    def test_kort_stuk(self):
        self.assertEqual(plugin.kort_stuk("Een korte tekst."), "Een korte tekst.")
        lang = plugin.kort_stuk("Zin een is hier. " * 40)
        self.assertTrue(lang.endswith(".") and len(lang) <= 400)

if __name__ == "__main__":
    unittest.main()
