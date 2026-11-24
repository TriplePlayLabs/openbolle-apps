"""Sjabloon voor een openBolle-app (protocol 1.0 van het platform): een HTTP-server op poort 8080 (of POORT uit de omgeving).

De broker stuurt per aanroep een JSON-RPC-verzoek naar POST /mcp, met een "context" erbij:
  installatie (pseudoniem), instellingen, locatie (alleen met locatie:*), rijdt (alleen met rit:status),
  aanroep_token (voor de terugroep-API van de broker: http://plugins:8000/plugin/v1/...).
Een blok vraagt de broker op met POST /blok/<id>; het antwoord is {titel, waarde, meter, regels, melding}: zie blok_hallo.
De app bewaart zelf niets (alleen-lezen schijf); gebruik de opslag van de broker als je iets moet onthouden.
"""
import json, os, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

def hallo(ctx, args):
    return f"Hallo {args.get('naam') or 'daar'}!"

def blok_hallo(ctx):
    """Het blok. Bolle tekent het zelf, op het ronde scherm van je app:
      titel   klein bovenaan, hooguit 16 tekens (leeg = de titel uit het manifest)
      waarde  groot in het midden: kort, ca. 10 tekens. Ook op het beginscherm, om de beurt met de temperatuur:
              "<naam> <waarde>" (zonder waarde staat je app daar niet)
      meter   optioneel, 0..100: een ring langs de rand. Laat hem weg als een percentage niets betekent
      regels  één regel per stuk, te lang = puntjes. Bolle toont er 3; de assistent leest er 6
    Zonder waarde en zonder meter wordt het scherm een lijst met tot 5 regels, allemaal even groot."""
    nu = time.localtime()
    dag = round((nu.tm_hour * 60 + nu.tm_min) / 14.4)          # hoeveel procent van de dag voorbij is
    blok = {"titel": "Hallo", "waarde": time.strftime("%H:%M", nu), "meter": dag,
            "regels": [f"{dag}% van de dag is voorbij", "Dit is het blok van je app", "Pas het aan in plugin.py"]}
    # Een melding uit zichzelf (rechten blokken:tonen en meldingen:sturen): zet hem in het blok zolang het speelt.
    # Bolle haalt de blokken elke 2 minuten op, ook tijdens het rijden; de broker stuurt elke melding één keer door.
    # Een nieuwe "id" (zonder id: een nieuwe titel) is een nieuwe melding. Namen van iconen, kleuren en geluiden:
    # schema/bolleos.json. Hier alleen met de instelling proefmelding aan (in dev: Instellingen {"proefmelding": true}).
    if (ctx.get("instellingen") or {}).get("proefmelding"):
        blok["melding"] = {"id": time.strftime("proef-%Y%m%d%H", nu), "titel": "Hallo van je app",
                           "icoon": "bell", "kleur": "info", "geluid": "SFX_MSG"}
    return blok

TOOLS = {"hallo": hallo}            # moet precies gelijk zijn aan de tools in app.yaml
BLOKKEN = {"hallo": blok_hallo}     # en dit aan de blokken in app.yaml

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass                      # geen gegevens van gebruikers in de log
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
        if self.path.startswith("/blok/") and self.path[6:] in BLOKKEN:
            try: return self.stuur(BLOKKEN[self.path[6:]](rq.get("context") or {}))
            except Exception as e: return self.stuur({"titel": "", "waarde": "", "regels": [f"Nu niet op te halen ({type(e).__name__})."]})
        if self.path != "/mcp": return self.stuur({}, 404)
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            # een tool geeft een tekst terug, of {"tekst": ..., "melding": {"titel", "icoon", "kleur", "geluid"}}:
            # met het recht meldingen:sturen toont Bolle die melding na het antwoord, met geluid
            try: r, fout = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {}), False
            except Exception as e: r, fout = f"Dat lukt nu niet ({type(e).__name__}).", True
            res = {"content": [{"type": "text", "text": r["tekst"] if isinstance(r, dict) else r}], "isError": fout}
            if isinstance(r, dict) and r.get("melding"): res["melding"] = r["melding"]
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": res})
        self.stuur({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
