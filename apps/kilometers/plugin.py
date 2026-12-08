"""App Kilometers (protocol 1.0 van het platform): een rittenregistratie, zakelijk en privé, vanzelf of met tikken.

Alleen de HTTP-kant; de delen staan in km/ (elk één doel):
  km/opslag.py   ritten en staat in de opslag van de broker (per installatie, alleen van deze gebruiker)
  km/ritten.py   hoe een rit eruitziet en de pure regels (kilometerstand, totalen, tarief van de Belastingdienst)
  km/auto.py     vanzelf bijhouden: beginnen bij wegrijden, stoppen na 5 minuten stilstaan (rit:status + plek)
  km/meten.py    de afstand schatten met de afgeronde plek (locatie:afgerond)
  km/loopt.py    de lopende rit beginnen en bewaren
  km/blok.py     de schermen op openBolle en in de app
  km/acties.py   de tikken (vragen:stellen; nooit tijdens het rijden)
  km/tools.py    de spraaktools
  km/export.py   de rittenlijst van een jaar als CSV (POST /export, de telefoon deelt hem)
  km/instel.py   de instellingen (situatie, standaard zakelijk of privé, kilometerstand, thuis en werk, doelen)

POST /mcp               tools/list | tools/call
POST /blok/kilometers   het scherm (en meteen vanzelf bijhouden)
POST /actie             een tik
POST /export            {"jaar"} -> {"bestand", "csv"}
GET  /gezond
Geen internet, en niets in de log (geen ritten, geen plekken).
"""
import json, os, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from km import acties, auto, blok as B, export, meten, opslag, ritten as R
from km.instel import Instellingen
from km.opslag import BrokerFout
from km.tools import TOOLS, Ongeldig

_slot = threading.Lock()          # lezen-aanpassen-schrijven van de opslag na elkaar

def met_data(ctx, doe, volgen=True):
    """Leest de ritten, neemt een nieuwe kilometerstand uit de instellingen over, houdt (bij een scherm of tik) de rit
    vanzelf bij, doet het eigenlijke werk en bewaart wat veranderde."""
    ins = Instellingen(ctx)
    with _slot:
        data = opslag.lees(ctx)
        if R.neem_stand_over(data.staat, ins.kmstand): data.markeer()
        if volgen: auto.volg(data, ctx, ins.automatisch, ins.standaard, time.time())
        try: return doe(data, ins)
        finally: opslag.bewaar(data)

def blok_kilometers(ctx):
    try: return met_data(ctx, lambda d, ins: B.blok(d, ins, meten.label(meten.plek(ctx), d.staat.get("plekken"))))
    except BrokerFout: return B.fout_blok()

def actie(ctx, a):
    return met_data(ctx, lambda d, ins: acties.doe(d, ins, ctx, a.get("actie") or "", a.get("antwoord") or "tik"))

def fouttekst(e):
    if isinstance(e, Ongeldig): return str(e)
    if isinstance(e, BrokerFout): return "Ik kan de ritten nu niet bewaren of lezen. Probeer het zo nog eens."
    return f"Dat lukt nu niet ({type(e).__name__})."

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
        if self.path == "/blok/kilometers":
            try: return self.stuur(blok_kilometers(ctx))
            except Exception as e: return self.stuur({"titel": "Kilometers", "waarde": "", "regels": [f"Nu niet op te halen ({type(e).__name__})."]})
        if self.path == "/actie":
            try: tekst = actie(ctx, {k: str(rq.get(k) or "") for k in ("blok", "actie", "antwoord")})
            except BrokerFout: tekst = "Nu niet te bewaren, probeer het zo"
            except Exception: tekst = "Dat lukt nu niet"
            return self.stuur({"tekst": tekst[:40]})
        if self.path == "/export":
            try: jaar = int(rq.get("jaar"))
            except (TypeError, ValueError): return self.stuur({}, 400)
            try: return self.stuur(met_data(ctx, lambda d, ins: export.export(d, ins, jaar), volgen=False))
            except BrokerFout: return self.stuur({}, 503)
        if self.path != "/mcp": return self.stuur({}, 404)
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            try: tekst, fout = met_data(ctx, lambda d, ins: TOOLS[p["name"]](d, ins, p.get("arguments") or {}), volgen=False), False
            except Exception as e: tekst, fout = fouttekst(e), True
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": tekst}], "isError": fout}})
        self.stuur({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
