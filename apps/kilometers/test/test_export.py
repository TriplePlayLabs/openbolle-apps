"""De rittenlijst als CSV, zoals de Belastingdienst hem wil zien."""
import csv, io, json, time, unittest
from hulp import Basis
from km import export, opslag, ritten as R, tijd
from km.instel import Instellingen
import plugin

class Export(Basis):
    INST = {"situatie": "zaak", "kenteken": "ab-123-c", "auto": "Skoda Enyaq", "thuis": "Dorpsstraat 1, Utrecht",
            "werk": "Stationsplein 2; Amersfoort", "kmstand": 45000}

    def maak(self):
        self.tik("plek-thuis", locatie={"lat": 52.09, "lon": 5.12}); self.tik("plek-werk", locatie={"lat": 52.16, "lon": 5.39})
        self.tik("start-z", locatie={"lat": 52.09, "lon": 5.12}); self.klok(self.t + 1500); self.tik("klaar", locatie={"lat": 52.16, "lon": 5.39})
        self.tik("start-p"); self.klok(self.t + 600); self.tik("klaar"); self.tik(f"plus10-{self.o.ritten()[-1][0]}")
        self.tik(f"doel-{self.o.ritten()[-1][0]}")

    def rijen(self):
        jaar = tijd.jaar_van(None)
        uit = plugin.met_data(self.ctx(), lambda d, ins: export.export(d, ins, jaar), volgen=False)
        self.assertEqual(uit["bestand"], f"kilometers-{jaar}.csv")
        self.assertTrue(uit["csv"].startswith("﻿"))
        return list(csv.reader(io.StringIO(uit["csv"][1:]), delimiter=";"))

    def test_kolommen_en_ritten(self):
        self.maak()
        rij = self.rijen()
        self.assertEqual(rij[2], ["Kenteken", "AB-123-C"])
        kop = rij.index(export.KOLOMMEN)
        z, p = rij[kop + 1], rij[kop + 2]
        self.assertEqual((z[3], z[6], z[7], z[8], z[9]), ("45000", "zakelijk", "Dorpsstraat 1, Utrecht", "Stationsplein 2; Amersfoort", "Woon-werk"))
        self.assertEqual((p[5], p[6], p[10]), ("10,0", "privé", "met tikken"))
        self.assertEqual(p[3], z[4])                                    # de standen sluiten aan
        self.assertIn(["Totaal privé (km)", "10,0"], rij)

    def test_sprong_in_de_kilometerstand(self):
        self.maak()
        self.INST = dict(self.INST, kmstand=46000)                      # de gebruiker gaf later een nieuwe stand
        self.tik("start-z"); self.klok(self.t + 600); self.tik("klaar")
        gat = [r for r in self.rijen() if len(r) > 6 and r[6] == "niet geregistreerd"]
        self.assertEqual(len(gat), 1)
        self.assertEqual(gat[0][4], "46000")

    def test_vergoeding_bij_eigen_auto(self):
        self.INST = {"situatie": "eigen"}
        self.tik("start-z"); self.klok(self.t + 60); self.tik("klaar"); self.tik(f"plus10-{self.o.ritten()[0][0]}")
        tarief = R.tarief(tijd.jaar_van(None))
        self.assertIn([f"Onbelaste vergoeding ({R.euro(tarief)} per zakelijke km)", R.euro(10 * tarief)], self.rijen())

    def test_geen_formules(self):
        self.assertEqual(export.cel("=SOM(A1)"), "'=SOM(A1)")
        self.assertEqual(export.cel("-12"), "-12")
        self.assertEqual(export.cel('a;"b"'), '"a;""b"""')

    def test_tarieven(self):
        self.assertEqual((R.tarief(2025), R.tarief(2026), R.tarief(2030), R.tarief(2010)), (23, 25, 25, 23))

if __name__ == "__main__":
    unittest.main()
