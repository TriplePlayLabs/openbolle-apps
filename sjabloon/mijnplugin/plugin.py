"""Sjabloon voor een openBolle-plugin (pluginprotocol 1.0): een HTTP-server op poort 8080.

De broker stuurt per aanroep een JSON-RPC-verzoek naar POST /mcp, met een "context" erbij:
  installatie (pseudoniem), instellingen, locatie (alleen met locatie:*), rijdt (alleen met rit:status),
  aanroep_token (voor de terugroep-API van de broker: http://plugins:8000/plugin/v1/...).
De plugin bewaart zelf niets (alleen-lezen schijf); gebruik de opslag van de broker als je iets moet onthouden.
"""
import json
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

def hallo(ctx, args):
    return f"Hallo {args.get('naam') or 'daar'}!"

TOOLS = {"hallo": hallo}     # moet precies gelijk zijn aan de tools in plugin.yaml

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass                      # geen gegevens van gebruikers in de log
    def stuur(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self.stuur({"ok": True}) if self.path == "/gezond" else self.stuur({}, 404)
    def do_POST(self):
        if self.path != "/mcp": return self.stuur({}, 404)
        rq = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            try: tekst, fout = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {}), False
            except Exception as e: tekst, fout = f"Dat lukt nu niet ({type(e).__name__}).", True
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": tekst}], "isError": fout}})
        self.stuur({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
