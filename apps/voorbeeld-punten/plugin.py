"""Voorbeeld-app: plekken op de kaart (protocol 1.0 van het platform, rechten kaart:punten en kaart:waarschuwen).

De broker vraagt de punten op met POST /punten, per vak van ongeveer 5 km. Er zit geen gebruiker in het verzoek:

  {"context": {"plugin": "voorbeeld-punten", "taal": "nl", "verzoek_id": "..."},
   "vak":    {"lat": 52.05, "lon": 5.10, "graden": 0.05},
   "gebied": {"zuid": 52.0, "west": 5.05, "noord": 52.15, "oost": 5.2}}

Geef de punten in het gebied terug (het vak plus één vak eromheen), hooguit 50:

  {"punten": [{"id": "con-52096-5121", "lat": 52.0961, "lon": 5.1214, "soort": "controle", "titel": "Controle",
               "tekst": "Proefpunt bij Utrecht", "richting": 180, "geldig_s": 1800}]}

  id        letters, cijfers, _ . -, hooguit 24 tekens; dezelfde plek houdt dezelfde id
  soort     controle, gevaar, afsluiting, parkeren of plek (alleen wat in app.yaml onder punten.soorten staat)
  titel     hooguit 20 tekens, tekst hooguit 70; kleur en icoon kiest openBolle
  richting  0..359, de rijrichting waarvoor het punt geldt (weglaten = beide kanten)
  geldig_s  verplicht, hooguit 86400; daarna verdwijnt het punt tot je het opnieuw geeft

Een punt dat niet klopt of buiten het gebied ligt valt weg; de rest blijft. Met punten.antwoorden: true in app.yaml
komt het antwoord op "Staat het er nog?" binnen op POST /punten/antwoord ({"id", "antwoord": "ja"|"nee"}), alleen van
gebruikers die dat goedvinden en zonder iets over die gebruiker.

De proefpunten: rond elk anker uit plekken.json vijf vaste punten, van elke soort één. Geen internet, geen opslag.

POST /punten            de punten van een gebied
POST /punten/antwoord   ja of nee bij een punt
POST /mcp               tools/list (leeg)
GET  /gezond
"""
import json, math, os, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HIER = os.path.dirname(os.path.abspath(__file__))
# soort, meters naar het noorden, meters naar het oosten, titel, richting (of None), geldig in seconden
PATROON = (("controle", 600, 0, "Controle", 180, 1800),
           ("gevaar", 0, 600, "Gevaar", None, 2700),
           ("afsluiting", -600, 0, "Weg dicht", None, 86400),
           ("parkeren", 0, -300, "Parkeren", None, 86400),
           ("plek", 0, 0, "Proefplek", None, 86400))
MAX_PUNTEN = 50
antwoorden = {"ja": 0, "nee": 0}       # alleen aantallen, in het geheugen
_slot = threading.Lock()

def lees_plekken(pad=None):
    """plekken.json -> (ankers, overal). Een anker dat niet klopt telt niet mee."""
    try:
        with open(pad or os.path.join(HIER, "plekken.json"), encoding="utf-8") as f: d = json.load(f)
    except (OSError, ValueError): return [], True
    ankers = []
    for a in d.get("ankers") or []:
        try: lat, lon = float(a["lat"]), float(a["lon"])
        except (KeyError, TypeError, ValueError): continue
        if -85 <= lat <= 85 and -180 <= lon <= 180: ankers.append((str(a.get("naam") or "")[:10], lat, lon))
    return ankers, bool(d.get("overal"))

ANKERS, OVERAL = lees_plekken()

def rond(naam, lat, lon):
    """De vijf proefpunten rond één anker."""
    uit = []
    for soort, noord, oost, titel, richting, geldig in PATROON:
        p = {"id": f"{soort[:3]}-{round(lat * 1000)}-{round(lon * 1000)}",
             "lat": round(lat + noord / 111320, 5), "lon": round(lon + oost / (111320 * math.cos(math.radians(lat))), 5),
             "soort": soort, "titel": titel, "tekst": f"Proefpunt bij {naam}" if naam else "Proefpunt", "geldig_s": geldig}
        if richting is not None: p["richting"] = richting
        uit.append(p)
    return uit

def punten(vak, gebied, ankers=None, overal=None):
    """De punten in het gebied. Met overal ook het patroon in het midden van het gevraagde vak."""
    ankers = ANKERS if ankers is None else ankers
    overal = OVERAL if overal is None else overal
    try:
        z, w, n, o = (float(gebied[k]) for k in ("zuid", "west", "noord", "oost"))
        vlat, vlon, graden = float(vak["lat"]), float(vak["lon"]), float(vak.get("graden") or 0.05)
    except (KeyError, TypeError, ValueError): return []
    kandidaten = list(ankers)
    if overal: kandidaten.append(("", vlat + graden / 2, vlon + graden / 2))
    uit, gezien = [], set()
    for naam, lat, lon in kandidaten:
        for p in rond(naam, lat, lon):
            if z <= p["lat"] <= n and w <= p["lon"] <= o and p["id"] not in gezien and len(uit) < MAX_PUNTEN:
                gezien.add(p["id"]); uit.append(p)
    return uit

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def stuur(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self.stuur({"ok": True}) if self.path == "/gezond" else self.stuur({}, 404)
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 65536: return self.stuur({}, 413)
        try: rq = json.loads(self.rfile.read(n) or b"{}")
        except ValueError: return self.stuur({}, 400)
        if not isinstance(rq, dict): return self.stuur({}, 400)
        if self.path == "/punten":
            return self.stuur({"punten": punten(rq.get("vak") or {}, rq.get("gebied") or {})})
        if self.path == "/punten/antwoord":
            if rq.get("antwoord") in antwoorden:
                with _slot: antwoorden[rq["antwoord"]] += 1
            return self.stuur({"ok": True})
        if self.path == "/mcp" and rq.get("method") == "tools/list":
            return self.stuur({"jsonrpc": "2.0", "id": rq.get("id"), "result": {"tools": []}})
        self.stuur({}, 404)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
