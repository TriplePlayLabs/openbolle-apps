"""Tests zonder netwerk: het scherm van de Homey-app op Bolle. Draaien: python3 -m unittest discover -s test"""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plugin

NAMEN = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "..", "schema", "bolleos.json")))

def dev(id, naam, klasse, **caps):
    return {"id": id, "name": naam, "class": klasse, "_kamer": "", "capabilitiesObj": {k: {"value": v} for k, v in caps.items()}}

HUIS = [dev("t", "Thermostaat", "thermostat", measure_temperature=20.5, target_temperature=21.0),
        dev("l1", "Plafond", "light", onoff=True), dev("l2", "Spots", "light", onoff=True), dev("l3", "Hal", "light", onoff=False),
        dev("s", "Voordeur", "lock", locked=True)]

class Blok(unittest.TestCase):
    def setUp(self):
        self.oud = plugin.lees
        plugin.sessies["ins"] = ("https://x", "s", "Homey van de familie Jansen")
    def tearDown(self):
        plugin.lees = self.oud
        plugin.sessies.clear()
    def blok(self, devs):
        plugin.lees = lambda ctx, max_oud_s=0: devs
        return plugin.blok({"installatie": "ins"}, "huis")

    def test_temperatuur_groot_en_kort(self):
        b = self.blok(HUIS)
        self.assertEqual(b, {"titel": "Homey van de fam", "waarde": "20,5°", "regels": ["2 lampen aan", "Verwarming op 21°"]})

    def test_zonder_thermostaat_de_lampen(self):
        self.assertEqual(self.blok(HUIS[1:])["waarde"], "2 lampen")
        b = self.blok([HUIS[3]])
        self.assertEqual(b["waarde"], "")                       # niets om groot te tonen: een lijst
        self.assertEqual(b["regels"], ["Alle lampen uit"])

    def test_eerst_wat_aandacht_vraagt(self):
        b = self.blok(HUIS + [dev("g", "Garage", "garagedoor", garagedoor_closed=False), dev("s2", "Achterdeur", "lock", locked=False)])
        self.assertEqual(b["regels"][:3], ["Achterdeur: niet op slot", "Garage: open", "2 lampen aan"])
        self.assertNotIn("melding", b)

    def test_melding_bij_rook(self):
        b = self.blok(HUIS + [dev("r1", "Rookmelder keuken", "sensor", alarm_smoke=True), dev("w", "Wasmachine", "sensor", alarm_water=True)])
        self.assertEqual(b["regels"][:2], ["Rookmelder keuken: alarm", "Wasmachine: alarm"])
        m = b["melding"]
        self.assertEqual(m, {"id": "alarm_smoke-r1", "titel": "Rookmelder thuis gaat af", "icoon": "warn", "kleur": "gevaar", "geluid": "SFX_MSG"})
        self.assertIn(m["icoon"], NAMEN["iconen"]); self.assertIn(m["kleur"], NAMEN["kleuren"]); self.assertIn(m["geluid"], NAMEN["geluiden"])
        for _, titel in plugin.ALARMEN: self.assertLessEqual(len(titel.encode()), 27)
        self.assertNotIn("melding", self.blok(HUIS + [dev("r1", "Rookmelder keuken", "sensor", alarm_smoke=False)]))

    def test_niet_gekoppeld(self):
        def niet(ctx, max_oud_s=0): raise plugin.NietGekoppeld()
        plugin.lees = niet
        b = plugin.blok({"installatie": "ander"}, "huis")
        self.assertEqual(b, {"titel": "Huis", "waarde": "", "regels": ["Nog niet gekoppeld", "Koppel eerst: Menu > Apps"]})

if __name__ == "__main__":
    unittest.main()
