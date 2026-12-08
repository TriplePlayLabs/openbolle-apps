"""Gedeeld door de tests: de opslag van de broker in het geheugen, en de klok vastzetten."""
import json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plugin
from km import opslag, tijd

UTRECHT, AMERSFOORT = {"lat": 52.09, "lon": 5.12}, {"lat": 52.16, "lon": 5.39}

class Opslag:
    """De opslag van de broker (opslag._broker nagespeeld): sleutel -> bytes."""
    def __init__(self): self.s = {}
    def __call__(self, ctx, sleutel, methode, body=None):
        if methode == "GET": return self.s.get(sleutel)
        if methode == "DELETE": self.s.pop(sleutel, None); return None
        self.s[sleutel] = body
    def json(self, sleutel): return json.loads(self.s[sleutel]) if sleutel in self.s else None
    def ritten(self): return self.json(f"ritten-{tijd.jaar_van(None)}") or []
    @property
    def staat(self): return self.json("staat") or {}

class Basis(unittest.TestCase):
    INST = {"situatie": "zaak"}
    def setUp(self):
        self.oud_broker, self.oud_tijd = opslag._broker, time.time
        self.o = opslag._broker = Opslag()
        self.t = time.time()
    def tearDown(self):
        opslag._broker = self.oud_broker; time.time = self.oud_tijd
    def klok(self, t):
        self.t = t; time.time = lambda: self.t
    def ctx(self, **k): return {"instellingen": dict(self.INST), "rijdt": False, **k}
    def blok(self, **k): return plugin.blok_kilometers(self.ctx(**k))
    def tik(self, actie, antwoord="tik", **k):
        return plugin.actie(self.ctx(**k), {"blok": "kilometers", "actie": actie, "antwoord": antwoord})
    def rijd(self, punten, stap=240):
        """Een rit: [(lat, lon, rijdt), ...], elke stap seconden een keer het scherm ophalen (zoals openBolle)."""
        for lat, lon, r in punten:
            self.klok(self.t + stap)
            self.blok(rijdt=r, locatie={"lat": lat, "lon": lon})
