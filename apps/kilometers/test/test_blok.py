"""Tests zonder netwerk: het scherm van de Kilometers-app op Bolle en de tikken. Draaien: python3 -m unittest discover -s test"""
import json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plugin

UTRECHT, AMERSFOORT = {"lat": 52.09, "lon": 5.12}, {"lat": 52.16, "lon": 5.39}

class Opslag:
    """De opslag van de broker in het geheugen (plugin._broker nagespeeld)."""
    def __init__(self, d=None): self.b = json.dumps(d).encode() if d is not None else None
    def __call__(self, ctx, methode, body=None):
        if methode == "GET": return self.b
        self.b = body
    @property
    def d(self): return json.loads(self.b)

class Basis(unittest.TestCase):
    def setUp(self):
        self.oud = plugin._broker
        nu = plugin.ams()
        self.maand, self.mnd = plugin.maand_van(nu), plugin.MAANDEN[nu.month - 1]
        self.vorige = f"{nu.year:04d}-{nu.month - 1:02d}" if nu.month > 1 else None
    def tearDown(self): plugin._broker = self.oud
    def opslag(self, d=None):
        plugin._broker = self.o = Opslag({"v": 1, "ritten": [], "maanden": {}, **(d or {})})
        return self.o
    def blok(self, d=None, **ctx):
        if d is not None: self.opslag(d)
        return plugin.blok_kilometers(ctx)
    def tik(self, actie, antwoord="tik", **ctx):
        return plugin.actie({"rijdt": False, **ctx}, {"blok": "kilometers", "actie": actie, "antwoord": antwoord})

class Blok(Basis):
    def test_leeg_begint_met_knoppen(self):
        b = self.blok({})
        self.assertEqual(b["waarde"], "")
        k, w, l = b["schermen"]
        self.assertEqual(k["soort"], "knoppen")
        self.assertEqual([x["tekst"] for x in k["knoppen"]], ["Zakelijk", "Privé"])
        self.assertEqual([x["actie"] for x in k["knoppen"]], ["start-z", "start-p"])
        self.assertEqual((w["soort"], w["waarde"], w["regel"]), ("waarde", "0", "Nog geen ritten"))
        self.assertEqual(l["soort"], "lijst")
        self.assertIn("Tik op Zakelijk of Privé", b["regels"])

    def test_zakelijk_deze_maand(self):
        b = self.blok({"ritten": [["2026-11-24", "z", 45230, 45318, 88, "Utrecht"]], "maanden": {self.maand: [1412, 88, 9, 3]}})
        self.assertEqual(b["waarde"], "1.412 km")
        self.assertLessEqual(len(b["titel"]), 16)
        self.assertTrue(b["titel"].startswith("Zakelijk "))
        self.assertEqual(b["regels"][:2], ["Privé 88 km", f"12 ritten in {self.mnd}"])
        k, w, l = b["schermen"]
        self.assertEqual([x["tekst"] for x in k["knoppen"]], ["Zakelijk", "Privé", "Wis rit"])
        self.assertEqual((w["soort"], w["waarde"], w["eenheid"], w["regel"]), ("waarde", "1.412", "km", "12 ritten"))
        self.assertEqual(l["rijen"][0], {"tekst": f"Privé {self.mnd}", "waarde": "88 km"})
        self.assertEqual(l["rijen"][-1]["waarde"], "88 km")

    def test_nieuwe_maand_zonder_ritten(self):
        if not self.vorige: self.skipTest("januari: geen eerdere maand dit jaar")
        b = self.blok({"ritten": [["2026-10-02", "z", None, None, 50, ""]], "maanden": {self.vorige: [1500, 40, 20, 2]}})
        self.assertEqual(b["waarde"], "")
        self.assertEqual(b["regels"], [f"Nog geen ritten in {self.mnd}", "Dit jaar 1.500 km zakelijk", "Dit jaar 40 km privé"])

    def test_rit_loopt(self):
        b = self.blok({"loopt": {"t": int(time.time()), "s": "z", "b": None, "d": "", "g": 12.4}})
        k, w = b["schermen"]
        self.assertEqual([x["actie"] for x in k["knoppen"]], ["klaar", "wis-vraag"])
        self.assertEqual(k["titel"], "12 km")
        self.assertEqual((w["titel"], w["waarde"], w["eenheid"]), ("Zakelijke rit", "12", "km"))
        self.assertEqual(b["waarde"], "12 km")
        self.assertTrue(b["regels"][0].startswith("Zakelijke rit sinds "))
        # een rit van vóór deze versie (met beginstand, zonder g) blijft werken
        b = self.blok({"loopt": {"t": int(time.time()), "s": "p", "b": 45230, "d": ""}})
        self.assertEqual(b["schermen"][1]["titel"], "Privérit")

    def test_na_klaar(self):
        b = self.blok({"loopt": {"t": int(time.time()), "s": "z", "b": None, "d": "", "g": 23.2, "k": 1, "km": 23}})
        a, c, w = b["schermen"]
        self.assertEqual([x["tekst"] for x in a["knoppen"]], ["Bewaar", "+1 km", "-1 km", "+10 km"])
        self.assertEqual([x["tekst"] for x in c["knoppen"]], ["-10 km", "Wis rit"])
        self.assertEqual(w["waarde"], "23")

    def test_teksten_passen(self):
        for d in ({}, {"ritten": [["2026-11-24", "z", None, None, 88, ""]], "maanden": {self.maand: [88, 0, 1, 0]}},
                  {"loopt": {"t": 1, "s": "z", "b": None, "d": "", "g": 3}},
                  {"loopt": {"t": 1, "s": "p", "b": None, "d": "", "k": 2, "km": 1999}}):
            for s in self.blok(d)["schermen"]:
                for k in s.get("knoppen", []): self.assertLessEqual(len(k["tekst"]), 10, k)
                for r in s.get("rijen", []): self.assertLessEqual(len(r["tekst"]), 24, r)
                self.assertLessEqual(len(s.get("regel", "")), 24, s)
                self.assertLessEqual(len(s.get("titel", "")), 24, s)
                self.assertLessEqual(len(s["knoppen"]) if "knoppen" in s else 2, 4)

    def test_geen_spraak_nodig(self):
        for d in ({}, {"loopt": {"t": 1, "s": "z", "b": None, "d": ""}}):
            tekst = json.dumps(self.blok(d), ensure_ascii=False).lower()
            for woord in ("zeg", "hey bolle", "vraag bolle", "spreek"): self.assertNotIn(woord, tekst)

    def test_titels_passen(self):
        for m in plugin.MAANDEN:
            t = f"Zakelijk {m}" if len(f"Zakelijk {m}") <= 16 else f"Zakelijk {m[:3]}."
            self.assertLessEqual(len(t), 16)

class Tikken(Basis):
    def test_hele_rit_met_tikken(self):
        self.opslag({"ritten": [["2026-10-02", "z", 45000, 45050, 50, "oud"]], "maanden": {"2026-10": [50, 0, 1, 0]}})
        self.assertEqual(self.tik("start-z", locatie=UTRECHT), "Zakelijke rit gestart")
        self.assertEqual(self.tik("start-p"), "Er loopt al een rit")
        self.assertEqual(self.o.d["loopt"]["p"][:2], [52.09, 5.12])
        d = self.o.d; d["loopt"]["p"][2] -= 600; self.o.b = json.dumps(d).encode()   # tien minuten later
        self.blok(rijdt=True, locatie={"lat": 52.12, "lon": 5.25})      # onderweg: Bolle haalt het scherm op
        g = self.o.d["loopt"]["g"]
        self.assertGreater(g, 8)
        self.blok(rijdt=False, locatie={"lat": 52.13, "lon": 5.30})     # stilstaand telt niet
        self.assertEqual(self.o.d["loopt"]["g"], g)
        d = self.o.d; d["loopt"]["p"][2] -= 600; self.o.b = json.dumps(d).encode()
        self.assertTrue(self.tik("klaar", locatie=AMERSFOORT).startswith("Rit gestopt: "))
        km = self.o.d["loopt"]["km"]
        self.assertTrue(15 <= km <= 25, km)                             # hemelsbreed Utrecht-Amersfoort ca. 20 km
        self.assertEqual(self.tik("plus-10"), f"{km + 10} km")
        self.assertEqual(self.tik("min-1"), f"{km + 9} km")
        self.assertEqual(self.tik("bewaar"), f"Bewaard: {km + 9} km zakelijk")
        d = self.o.d
        self.assertNotIn("loopt", d)
        self.assertEqual(len(d["ritten"]), 2)                           # de oude rit blijft
        self.assertEqual(d["ritten"][0][5], "oud")
        self.assertEqual(d["ritten"][-1][1:5], ["z", None, None, km + 9])
        self.assertEqual(d["maanden"][self.maand][0], km + 9)
        self.assertNotIn("p", json.dumps(d["ritten"]))                   # geen plek bij een bewaarde rit

    def test_zonder_gps_met_de_knoppen(self):
        self.opslag()
        self.tik("start-p")
        self.assertEqual(self.tik("klaar"), "Rit gestopt: 0 km")
        self.assertEqual(self.tik("bewaar"), "Eerst de afstand: tik op +1 km")
        self.tik("plus-10"); self.tik("plus-1"); self.tik("plus-1")
        self.assertEqual(self.tik("bewaar"), "Bewaard: 12 km privé")
        self.assertEqual(self.o.d["maanden"][self.maand], [0, 12, 0, 1])

    def test_niet_onder_nul(self):
        self.opslag({"loopt": {"t": 1, "s": "z", "b": None, "d": "", "k": 2, "km": 3}})
        self.assertEqual(self.tik("min-10"), "0 km")

    def test_knoppen_op_het_verkeerde_moment(self):
        self.opslag()
        self.assertEqual(self.tik("klaar"), "Er loopt geen rit")
        self.assertEqual(self.tik("bewaar"), "Tik eerst op Klaar")
        self.assertEqual(self.tik("plus-1"), "Tik eerst op Klaar")
        self.assertEqual(self.tik("wis-vraag"), "Er is geen rit om te wissen")
        self.assertEqual(self.tik("onzin"), "Dat ken ik niet")

    def test_rit_met_beginstand_krijgt_eindstand(self):
        self.opslag({"loopt": {"t": int(time.time()), "s": "z", "b": 45230, "d": "Utrecht"}})
        self.tik("klaar"); self.tik("plus-10")
        self.tik("bewaar")
        self.assertEqual(self.o.d["ritten"][-1][1:], ["z", 45230, 45240, 10, "Utrecht"])

    def test_wissen_met_vraag(self):
        self.opslag({"ritten": [["2026-11-24", "z", None, None, 88, ""]], "maanden": {"2026-11": [88, 0, 1, 0]}})
        self.assertEqual(self.tik("wis", "ja"), "Tik nog eens op Wis rit")    # zonder vraag niets
        self.tik("wis-vraag")
        v, = self.blok()["schermen"]
        self.assertEqual((v["soort"], v["vraag"]["tekst"], v["vraag"]["actie"]), ("vraag", "Laatste rit wissen?", "wis"))
        self.assertEqual(self.tik("wis", "nee"), "Niets gewist")
        self.assertEqual(len(self.o.d["ritten"]), 1)
        self.tik("wis-vraag")
        self.assertEqual(self.tik("wis", "ja"), "De laatste rit is gewist")
        self.assertEqual(self.o.d["ritten"], [])
        self.assertEqual(self.o.d["maanden"]["2026-11"], [0, 0, 0, 0])

    def test_lopende_rit_wissen(self):
        self.opslag({"ritten": [["2026-11-24", "z", None, None, 88, ""]]})
        self.tik("start-z"); self.tik("wis-vraag")
        self.assertEqual(self.blok()["schermen"][0]["vraag"]["tekst"], "Deze rit wissen?")
        self.assertEqual(self.tik("wis", "ja"), "De rit is gewist")
        self.assertNotIn("loopt", self.o.d)
        self.assertEqual(len(self.o.d["ritten"]), 1)

    def test_vraag_verloopt(self):
        self.opslag({"ritten": [["2026-11-24", "z", None, None, 88, ""]], "vraag": {"a": "wis", "t": 1}})
        self.assertEqual(self.blok()["schermen"][0]["soort"], "knoppen")
        self.assertEqual(self.tik("wis", "ja"), "Tik nog eens op Wis rit")

class Meten(unittest.TestCase):
    def test_sprong_telt_niet(self):
        l = {"p": [52.09, 5.12, 1000]}
        self.assertTrue(plugin.meet(l, (53.2, 6.5), 1060))               # 150 km in een minuut
        self.assertEqual(l.get("g", 0), 0)
        self.assertEqual(l["p"][:2], [53.2, 6.5])

    def test_ruis_telt_niet(self):
        l = {"p": [52.09, 5.12, 1000]}
        self.assertFalse(plugin.meet(l, (52.091, 5.12), 1120))
        self.assertEqual(l["p"][2], 1000)

class Tools(Basis):
    """De tools blijven (voor later); een rit die met een tik begon, sluit je met Klaar af."""
    def test_rit_einde_zonder_beginstand(self):
        self.opslag({"loopt": {"t": 1, "s": "z", "b": None, "d": ""}})
        with self.assertRaises(plugin.Ongeldig): plugin.rit_einde({}, {"eindstand": 45318})

    def test_overzicht_met_lopende_tikrit(self):
        self.opslag({"loopt": {"t": int(time.time()), "s": "z", "b": None, "d": ""}})
        self.assertNotIn("None", plugin.kilometers_overzicht({}, {}))

    def test_geen_zeg_in_tools(self):
        self.opslag()
        self.assertNotIn("Zeg", plugin.rit_start({}, {"soort": "zakelijk", "beginstand": 45230}))

if __name__ == "__main__":
    unittest.main()
