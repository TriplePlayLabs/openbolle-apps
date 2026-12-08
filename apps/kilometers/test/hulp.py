"""Gedeeld door de tests: de opslag van de broker in het geheugen."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plugin
from km import opslag, tijd

class Opslag:
    """De opslag van de broker (opslag._broker nagespeeld): sleutel -> bytes. Versie 3 schrijft nooit."""
    def __init__(self): self.s, self.geschreven = {}, []
    def __call__(self, ctx, sleutel, methode, body=None):
        if methode == "GET": return self.s.get(sleutel)
        self.geschreven.append((methode, sleutel))
        if methode == "DELETE": self.s.pop(sleutel, None); return None
        self.s[sleutel] = body

class Basis(unittest.TestCase):
    def setUp(self):
        self.oud_broker = opslag._broker
        self.o = opslag._broker = Opslag()
    def tearDown(self): opslag._broker = self.oud_broker
    def zet(self, sleutel, x): self.o.s[sleutel] = json.dumps(x).encode()
