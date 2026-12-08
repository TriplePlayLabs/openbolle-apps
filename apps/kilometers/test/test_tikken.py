"""De knoppen: elke tik doet één ding en het volgende scherm laat het zien."""
import json, time, unittest
from hulp import Basis, UTRECHT, AMERSFOORT
from km import ritten as R

class Tikken(Basis):
    def test_zelf_beginnen_en_klaar(self):
        self.assertEqual(self.tik("start-z", locatie=UTRECHT), "Zakelijke rit begonnen")
        self.assertEqual(self.tik("start-p"), "Er loopt al een rit")
        self.assertEqual(self.blok()["schermen"][0]["knoppen"][0]["actie"], "klaar")
        self.klok(self.t + 1200)
        self.assertTrue(self.tik("klaar", locatie=AMERSFOORT).startswith("Bewaard: "))
        r, = self.o.ritten()
        self.assertEqual((r[R.SOORT], r[R.HOE]), ("z", "t"))
        self.assertTrue(15 <= r[R.KM] <= 25)
        b = self.blok()                                             # meteen nakijken
        self.assertEqual(b["schermen"][2]["titel"][:4], "Rit ")
        self.assertEqual(b["schermen"][0]["knoppen"][0]["actie"], f"plus1-{r[R.ID]}")

    def test_zakelijk_prive_wisselen(self):
        self.tik("start-z"); self.klok(self.t + 60)
        self.assertEqual(self.tik("soort-loopt", "uit"), "Nu een privérit")
        self.assertEqual(self.o.staat["loopt"]["s"], "p")
        self.tik("plus1-1")
        self.klok(self.t + 60); self.tik("klaar")
        rid = self.o.ritten()[0][R.ID]
        self.assertEqual(self.tik(f"soort-{rid}", "aan"), "Zakelijke rit: 0 km")
        self.assertEqual(self.tik(f"soort-{rid}", "aan"), "Zakelijke rit: 0 km")   # aan blijft aan (geen wissel)
        self.assertEqual(self.tik(f"soort-{rid}"), "Privérit: 0 km")              # een gewone tik wisselt
        self.assertEqual(self.tik("soort-999", "aan"), "Die rit is er niet meer")

    def test_afstand_en_kilometerstand(self):
        self.INST = {"situatie": "zaak", "kmstand": 45000}
        self.tik("start-p"); self.klok(self.t + 60); self.tik("klaar")
        rid = self.o.ritten()[0][R.ID]
        self.tik(f"plus10-{rid}"); self.tik(f"plus1-{rid}"); self.tik(f"plus1-{rid}"); self.tik(f"min1-{rid}")
        r, = self.o.ritten()
        self.assertEqual((r[R.KM], r[R.BSTAND], r[R.ESTAND]), (11, 45000, 45011))
        self.assertEqual(self.o.staat["stand"]["km"], 45011)
        self.assertEqual(self.tik(f"min10-{rid}"), "1 km"); self.assertEqual(self.tik(f"min10-{rid}"), "0 km")

    def test_doel_rondgaan(self):
        self.INST = {"situatie": "zaak", "doelen": "Kantoor, Klant Jansen"}
        self.tik("start-z"); self.klok(self.t + 60); self.tik("klaar")
        rid = self.o.ritten()[0][R.ID]
        self.assertEqual([self.tik(f"doel-{rid}") for _ in range(4)],
                         ["Doel: Woon-werk", "Doel: Kantoor", "Doel: Klant Jansen", "Doel: geen"])

    def test_vorige_rit_en_wissen(self):
        for _ in range(2):
            self.tik("start-z"); self.klok(self.t + 600); self.tik("plus1-0"); self.tik("klaar"); self.tik("terug")
        a, b = self.o.ritten()
        self.assertEqual(self.tik("ritten"), "Laatste rit")
        self.assertEqual(self.o.staat["kies"]["id"], b[R.ID])
        self.tik(f"vorige-{b[R.ID]}")
        self.assertEqual(self.o.staat["kies"]["id"], a[R.ID])
        self.assertEqual(self.tik(f"vorige-{a[R.ID]}"), "Dit is de oudste rit")
        self.assertEqual(self.tik("wis", "ja"), "Tik nog eens op Wis rit")
        self.tik(f"wisvraag-{a[R.ID]}")
        v, = self.blok()["schermen"]
        self.assertEqual((v["soort"], v["vraag"]["actie"]), ("vraag", "wis"))
        self.assertEqual(self.tik("wis", "nee"), "Niets gewist")
        self.tik(f"wisvraag-{a[R.ID]}")
        self.assertEqual(self.tik("wis", "ja"), "De rit is gewist")
        self.assertEqual([r[R.ID] for r in self.o.ritten()], [b[R.ID]])

    def test_lopende_rit_wissen(self):
        self.tik("start-z"); self.tik("wisvraag-loopt")
        self.assertEqual(self.blok()["schermen"][0]["vraag"]["tekst"], "Deze rit wissen?")
        self.assertEqual(self.tik("wis", "ja"), "De rit is gewist")
        self.assertNotIn("loopt", self.o.staat)

    def test_thuis_en_werk(self):
        self.assertEqual(self.tik("plekken"), "Thuis en werk")
        self.assertEqual(self.blok()["schermen"][0]["titel"], "Thuis en werk")
        self.assertEqual(self.tik("plek-thuis"), "Geen plek bekend, probeer het zo")
        self.assertEqual(self.tik("plek-thuis", locatie=UTRECHT), "Thuis bewaard")
        self.assertEqual(self.tik("plek-werk", locatie=AMERSFOORT), "Werk bewaard")
        self.assertEqual(self.o.staat["plekken"], {"thuis": [52.09, 5.12], "werk": [52.16, 5.39]})
        self.tik("terug")
        self.tik("start-z", locatie=UTRECHT); self.klok(self.t + 1200); self.tik("klaar", locatie=AMERSFOORT)
        r, = self.o.ritten()
        self.assertEqual((r[R.VAN], r[R.NAAR], r[R.DOEL]), ("thuis", "werk", "Woon-werk"))
        self.assertEqual(self.tik("plek-wis"), "Thuis en werk vergeten")

    def test_verkeerde_momenten(self):
        self.assertEqual(self.tik("klaar"), "Er loopt geen rit")
        self.assertEqual(self.tik("ritten"), "Nog geen ritten")
        self.assertEqual(self.tik("plus1-5"), "Die rit is er niet meer")
        self.assertEqual(self.tik("wisvraag-loopt"), "Er loopt geen rit")
        self.assertEqual(self.tik("onzin"), "Dat ken ik niet")
        self.assertEqual(self.tik("plus1-x"), "Die rit is er niet meer")

if __name__ == "__main__":
    unittest.main()
