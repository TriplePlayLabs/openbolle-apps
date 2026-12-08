"""App Kilometers, versie 3: verhuisd naar de openBolle-app (Mijn auto > Rittenregistratie).

De rittenregistratie staat sinds versie 3 alleen nog op de telefoon. Deze app houdt niets meer bij en staat niet meer
in de winkel (uit_winkel). Hij doet nog één ding: wie hem had, krijgt zijn ritten één keer over naar de openBolle-app.
De app haalt per jaar POST /export op (km/verhuis.py), bewaart de ritten op de telefoon en verwijdert daarna deze app;
de broker wist dan de opslag. Wie de app alleen op openBolle had, ziet dat de ritten in de openBolle-app staan.

POST /blok/kilometers   een scherm met die uitleg, en "export" met de jaren waarin ritten staan
POST /export            {"jaar"} -> {"bestand", "csv"} in de vorm van km/verhuis.py
GET  /gezond
Geen internet, en niets in de log (geen ritten, geen plekken).
"""
import json, os, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from km import opslag, verhuis
from km.opslag import BrokerFout

UITLEG = "Kilometers zit nu in de openBolle-app"
_slot = threading.Lock()


def blok_kilometers(ctx):
    with _slot: d = opslag.lees(ctx)
    js = verhuis.jaren(d)
    b = {"soort": "waarde", "titel": "Kilometers", "waarde": "", "regel": "Nu in de openBolle-app",
         "regels": [UITLEG + ", bij Mijn auto. Je ritten gaan daar vanzelf heen en staan dan alleen op je telefoon."]}
    if js: b["export"] = {"tekst": "Ritten overzetten", "jaren": js}
    return b


def export(ctx, jaar):
    with _slot: d = opslag.lees(ctx)
    return verhuis.export(d, jaar)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass                      # geen ritten in de log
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
        ctx = rq.get("context") if isinstance(rq.get("context"), dict) else {}
        if self.path == "/mcp":                          # geen tools meer (3.0.0), wel een geldig antwoord voor het contract
            return self.stuur({"jsonrpc": "2.0", "id": rq.get("id"), "result": {"tools": []}})
        if self.path == "/blok/kilometers":
            try: return self.stuur(blok_kilometers(ctx))
            except Exception as e: return self.stuur({"titel": "Kilometers", "waarde": "", "regels": [f"{UITLEG}. ({type(e).__name__})"]})
        if self.path == "/export":
            try: jaar = int(rq.get("jaar"))
            except (TypeError, ValueError): return self.stuur({}, 400)
            try: return self.stuur(export(ctx, jaar))
            except BrokerFout: return self.stuur({}, 503)
        self.stuur({}, 404)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
