"""Het scherm van Kilometers op openBolle en in de app: wat er staat en dat alles past."""
import json, time, unittest
from hulp import Basis
from km import ritten as R, tijd

def rit(rid, dagen_terug=0, soort="z", km=23.0, **k):
    t = int(time.time()) - dagen_terug * 86400 - 3600
    return R.nieuw(rid, t, t + 1800, soort, km, k.get("van", "thuis"), k.get("naar", "werk"), k.get("doel", ""), k.get("hoe", "a"))

class Scherm(Basis):
    def zet(self, ritten=(), **staat):
        j = tijd.jaar_van(None)
        self.o.s["staat"] = json.dumps({"v": 2, "volgnr": 99, "jaren": [j], "oud": {}, **staat}).encode()
        self.o.s[f"ritten-{j}"] = json.dumps(list(ritten)).encode()

    def test_leeg(self):
        b = self.blok()
        k, w, o = b["schermen"]
        self.assertEqual([x["actie"] for x in k["knoppen"]], ["start-z", "start-p", "ritten", "plekken"])
        self.assertEqual((w["titel"], w["waarde"], w["regel"]), (f"Privé {tijd.ams().year}", "0", "Nog geen ritten"))
        self.assertEqual(o["titel"], "Overzicht")
        self.assertEqual(b["export"], {"tekst": "Rittenlijst (CSV)", "jaren": [tijd.ams().year]})

    def test_auto_van_de_zaak_telt_prive_tegen_500(self):
        self.zet([rit(1, soort="p", km=120), rit(2, km=40)])
        b = self.blok()
        w = b["schermen"][1]
        self.assertEqual((w["waarde"], w["meter"], w["regel"]), ("120", 24, "Nog 380 km tot 500"))
        self.assertEqual(b["waarde"], "120 km")
        lijst = b["schermen"][2]
        self.assertEqual([r["aan"] for r in lijst["rijen"]], [True, False])   # nieuwste eerst; aan = zakelijk
        self.assertEqual(lijst["rijen"][0]["actie"], "soort-2")

    def test_eigen_auto_toont_vergoeding(self):
        self.INST = {"situatie": "eigen"}
        self.zet([rit(1, km=100)])
        w = self.blok()["schermen"][1]
        self.assertTrue(w["titel"].startswith("Zakelijk "))
        self.assertEqual(w["regel"], f"{R.euro(100 * R.tarief(tijd.ams().year))} vergoeding")

    def test_rit_loopt(self):
        self.zet(loopt={"t": int(time.time()), "s": "z", "b": None, "d": "", "g": 12.4, "hoe": "t"})
        b = self.blok()
        k, w, l = b["schermen"]
        self.assertEqual([x["actie"] for x in k["knoppen"]], ["klaar", "wisvraag-loopt"])
        self.assertEqual((w["titel"], w["waarde"]), ("Zakelijke rit", "12"))
        self.assertEqual(l["rijen"][0], {"tekst": "Zakelijk", "aan": True, "actie": "soort-loopt"})
        self.assertEqual(b["waarde"], "12 km")

    def test_rijdend_een_regel_genoeg(self):
        self.zet(loopt={"t": int(time.time()), "s": "p", "b": None, "d": "", "g": 3, "hoe": "a", "lb": int(time.time())})
        b = self.blok(rijdt=True)
        self.assertEqual((b["titel"], b["waarde"]), ("Privérit", "3 km"))
        self.assertTrue(b["regel"].startswith("Sinds "))

    def test_teksten_passen(self):
        lang = rit(7, km=1999.9, doel="Een heel lang doel voor een klant")
        for staat in ({}, {"loopt": {"t": 1, "s": "z", "b": None, "d": "Klant Jansen BV", "g": 3, "hoe": "a"}},
                      {"kies": {"id": 7, "t": time.time()}}, {"zicht": {"t": time.time()}},
                      {"vraag": {"a": "wis", "id": 7, "t": time.time()}}):
            self.zet([lang] * 1 + [rit(i) for i in range(1, 5)], **staat)
            for inst in ({"situatie": "zaak"}, {"situatie": "ondernemer"}):
                self.INST = inst
                b = self.blok()
                self.assertLessEqual(len(b["schermen"]), 4)
                self.assertLessEqual(len(b["titel"]), 24); self.assertLessEqual(len(b["waarde"]), 24)
                for s in b["schermen"]:
                    for k in s.get("knoppen", []): self.assertLessEqual(len(k["tekst"]), 10, k)
                    for r in s.get("rijen", []):
                        self.assertLessEqual(len(r["tekst"]), 24, r); self.assertLessEqual(len(r.get("waarde", "")), 10, r)
                    for f in ("titel", "regel"): self.assertLessEqual(len(s.get(f, "")), 24, s)
                    self.assertLessEqual(len(s.get("knoppen", [])), 4); self.assertLessEqual(len(s.get("rijen", [])), 4)
                    for x in s.get("knoppen", []) + s.get("rijen", []):
                        if "actie" in x: self.assertRegex(x["actie"], r"^[a-z0-9-]{1,32}$")

    def test_woorden(self):
        """Geen spraak nodig, geen losse 'Bolle', geen pijltjes of emoji, nooit 'flitsapp'."""
        for staat in ({}, {"loopt": {"t": 1, "s": "z", "b": None, "d": "", "hoe": "t"}}, {"zicht": {"t": time.time()}}):
            self.zet([rit(1)], **staat)
            tekst = json.dumps(self.blok(), ensure_ascii=False)
            for woord in ("zeg ", "Hey Bolle", " Bolle", "flitsapp", "→", "->"): self.assertNotIn(woord, tekst)
            self.assertTrue(all(ord(c) < 0x2190 or c == "€" for c in tekst), tekst)

if __name__ == "__main__":
    unittest.main()
