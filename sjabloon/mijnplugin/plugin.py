"""Sjabloon voor een openBolle-plugin (pluginprotocol 1.0): een HTTP-server op poort 8080 (of POORT uit de omgeving).

De broker stuurt per aanroep een JSON-RPC-verzoek naar POST /mcp, met een "context" erbij:
  installatie (pseudoniem), instellingen, locatie (alleen met locatie:*), rijdt (alleen met rit:status),
  aanroep_token (voor de terugroep-API van de broker: http://plugins:8000/plugin/v1/...).
Een blok (tegel op het scherm) vraagt de broker op met POST /blok/<id>; het antwoord is {titel, waarde, regels}.
De plugin bewaart zelf niets (alleen-lezen schijf); gebruik de opslag van de broker als je iets moet onthouden.
"""
import json, os, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

def hallo(ctx, args):
    return f"Hallo {args.get('naam') or 'daar'}!"

def blok_hallo(ctx):
    return {"titel": "Hallo", "waarde": time.strftime("%H:%M"), "regels": ["Dit is het blok van je plugin.", "Pas het aan in plugin.py."]}

TOOLS = {"hallo": hallo}            # moet precies gelijk zijn aan de tools in plugin.yaml
BLOKKEN = {"hallo": blok_hallo}     # en dit aan de blokken in plugin.yaml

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
