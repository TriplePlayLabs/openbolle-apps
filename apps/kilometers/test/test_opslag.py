"""De opslag: versie 1 wordt omgezet zonder iets kwijt te raken, en wat niet meer past valt netjes weg."""
import json, time, unittest
from datetime import date
from hulp import Basis
from km import opslag, ritten as R, tijd

class Omzetten(Basis):
    def test_versie_1(self):
        nu = tijd.ams(); m = f"{nu.year:04d}-{nu.month:02d}"
        self.o.s["ritten"] = json.dumps({"v": 1, "ritten": [[nu.date().isoformat(), "z", 45230, 45318, 88, "Utrecht"]],
                                         "maanden": {m: [1412, 88, 9, 3]},
                                         "loopt": {"t": int(time.time()), "s": "p", "b": None, "d": "", "g": 4.2}}).encode()
        b = self.blok()
        self.assertNotIn("ritten", self.o.s)                          # de oude sleutel is weg
        r, = self.o.ritten()
        self.assertEqual((r[R.SOORT], r[R.KM], r[R.BSTAND], r[R.ESTAND], r[R.DOEL], r[R.HOE]), ("z", 88, 45230, 45318, "Utrecht", "m"))
        self.assertEqual(self.o.staat["oud"][m], [1324, 88, 8, 3])    # wat al uit de 100 ritten was gevallen
        self.assertEqual(self.o.staat["loopt"]["g"], 4.2)
        d = opslag.lees({})
        self.assertEqual(R.totalen(d.alle(), d.oud(), m), [1412, 88, 9, 3])
        self.assertEqual(b["titel"], "Privérit")

    def test_versie_1_na_klaar_wordt_bewaard(self):
        self.o.s["ritten"] = json.dumps({"v": 1, "ritten": [], "maanden": {},
                                         "loopt": {"t": int(time.time()) - 900, "s": "z", "b": None, "d": "", "k": int(time.time()), "km": 17}}).encode()
        self.blok()
        self.assertEqual(self.o.ritten()[0][R.KM], 17)
        self.assertNotIn("loopt", self.o.staat)

class Grenzen(Basis):
    def test_te_vol_houdt_de_totalen(self):
        oud = opslag.MAX_BYTES
        opslag.MAX_BYTES = 2000
        try:
            for i in range(40):
                self.tik("start-z"); self.klok(self.t + 60); self.tik("klaar"); self.tik("terug")
        finally: opslag.MAX_BYTES = oud
        d = opslag.lees({})
        self.assertLess(len(d.alle()), 40)
        jaar = f"{tijd.jaar_van(None):04d}"
        self.assertEqual(R.totalen(d.alle(), d.oud(), jaar)[2], 40)

    def test_oude_jaren_gaan_weg(self):
        j = tijd.jaar_van(None)
        t = int(time.time()) - 3 * 366 * 86400
        self.o.s["staat"] = json.dumps({"v": 2, "volgnr": 5, "jaren": [j - 3], "oud": {}}).encode()
        self.o.s[f"ritten-{j - 3}"] = json.dumps([R.nieuw(1, t, t, "z", 10)]).encode()
        self.tik("start-z")
        self.assertNotIn(f"ritten-{j - 3}", self.o.s)
        self.assertEqual(self.o.staat["jaren"], [])

if __name__ == "__main__":
    unittest.main()
