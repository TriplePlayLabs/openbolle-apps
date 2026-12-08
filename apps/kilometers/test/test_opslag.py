"""Versie 3 verhuist: ritten van versie 1 (1.2.1) en 2 (2.0.0) komen in de vorm van km/verhuis.py naar de telefoon,
en de app schrijft zelf niets meer in de opslag."""
import time, unittest
from hulp import Basis
import plugin
from km import ritten as R, tijd, verhuis

class Verhuizen(Basis):
    def test_versie_2_per_jaar(self):
        j = tijd.jaar_van(None); t = int(time.time()) - 3600
        self.zet("staat", {"v": 2, "volgnr": 3, "jaren": [j - 1, j], "oud": {}})
        self.zet(f"ritten-{j}", [R.nieuw(2, t, t + 1800, "z", 23.4, "thuis", "werk", "", "a", 45200, 45223)])
        self.zet(f"ritten-{j - 1}", [R.nieuw(1, t - 400 * 86400, t - 400 * 86400 + 900, "p", 8, "", "52.09,5.12", "=SOM(1)", "t")])
        b = plugin.blok_kilometers({})
        self.assertEqual(b["export"]["jaren"], [j, j - 1])
        self.assertIn("openBolle-app", b["regels"][0])
        e = plugin.export({}, j)
        self.assertEqual(e["bestand"], f"kilometers-verhuis-{j}.csv")
        regels = e["csv"].strip().split("\r\n")
        self.assertEqual(regels[0], f"kilometers-verhuis;1;{j}")
        self.assertEqual(regels[1].split(";"), verhuis.KOLOMMEN)
        self.assertEqual(regels[2], f"2;{t};{t + 1800};z;23.4;45200;45223;thuis;werk;Woon-werk;a")
        oud = plugin.export({}, j - 1)["csv"].strip().split("\r\n")[2]
        self.assertTrue(oud.endswith(";p;8.0;;;;52.09,5.12;'=SOM(1);t"), oud)          # geen formule
        self.assertEqual(self.o.geschreven, [])

    def test_versie_1(self):
        nu = tijd.ams()
        self.zet("ritten", {"v": 1, "ritten": [[nu.date().isoformat(), "z", 45230, 45318, 88, "Utrecht"]], "maanden": {}})
        b = plugin.blok_kilometers({})
        self.assertEqual(b["export"]["jaren"], [nu.year])
        r = plugin.export({}, nu.year)["csv"].strip().split("\r\n")[2].split(";")
        self.assertEqual((r[3], r[4], r[5], r[6], r[9], r[10]), ("z", "88.0", "45230", "45318", "Utrecht", "m"))

    def test_leeg(self):
        b = plugin.blok_kilometers({})
        self.assertNotIn("export", b)
        self.assertEqual(plugin.export({}, 2026)["csv"].count("\r\n"), 2)

if __name__ == "__main__":
    unittest.main()
