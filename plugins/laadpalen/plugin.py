"""Plugin Laadpalen (pluginprotocol 1.0). Stateloos; praat alleen met de broker (geen internet in de sandbox).

POST /mcp        tools/list | tools/call  (de broker zet "context" in het verzoek: instellingen, locatie, aanroep_token)
POST /blok/<id>  inhoud van een blok: {"titel", "waarde" (kort, voor de tegel), "regels": [...]}
GET  /gezond
"""
import json, os, urllib.parse, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

BROKER = os.environ.get("BROKER_URL", "http://plugins:8000")
STEK = {"IEC_62196_T2": "T2", "IEC_62196_T2_COMBO": "CCS", "CHADEMO": "CHADEMO", "TESLA_S": "TESLA"}
NAAM = {"T2": "type 2", "CCS": "CCS", "CHADEMO": "CHAdeMO", "TESLA": "Tesla"}

def km(x): return f"{x:.1f}".replace(".", ",") + " km"

def broker(pad, ctx, q=None):
    url = f"{BROKER}/plugin/v1{pad}" + ("?" + urllib.parse.urlencode(q) if q else "")
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + ctx["aanroep_token"]})
    with urllib.request.urlopen(r, timeout=3) as x: return json.load(x)

def dichtbij(ctx, a):
    loc = ctx.get("locatie")
    if not loc: return "Bolle weet nu niet waar hij is (geen GPS). Zeg dat kort."
    ins = ctx.get("instellingen") or {}
    snel = bool(a.get("snelladen"))
    q = {"lat": loc["lat"], "lon": loc["lon"], "n": 3,
         "r": min(float(a.get("max_km") or ins.get("straal_km") or 5), 50),
         "min_kw": 50 if snel else ins.get("min_vermogen_kw", 0),
         "vrij": "1" if a.get("alleen_vrij", True) else "0"}
    stek = [STEK[s] for s in ins.get("stekker") or [] if s in STEK]
    if snel: stek = [s for s in stek if s in ("CCS", "CHADEMO", "TESLA")] or ["CCS"]
    if stek: q["stekker"] = ",".join(stek)
    lp = broker("/data/laadpalen", ctx, q).get("laadpalen") or []
    if not lp:
        return f"Geen {'vrije ' if q['vrij'] == '1' else ''}{'snel' if snel else ''}laadpalen binnen {km(q['r'])} die bij je instellingen passen."
    regels = [f"{p['naam']} ({p['plaats']}), {km(p['afstand_km'])}, tot {p['max_kw']} kW, {p['vrij']} van {p['totaal']} vrij, "
              f"{p['beheerder'] or 'onbekende beheerder'} [id {p['id']}]" for p in lp]
    return "Dichtstbij eerst: " + "; ".join(regels) + ". Noem de eerste kort; de rest alleen als ernaar gevraagd wordt. Noem nooit het id."

def status(ctx, a):
    lid = str(a.get("locatie_id") or "")
    if not lid: return "Geen locatie_id opgegeven."
    try: p = broker("/data/laadpaal/" + urllib.parse.quote(lid, safe=""), ctx)
    except urllib.error.HTTPError: return "Die laadlocatie ken ik niet."
    stek = ", ".join(NAAM.get(s, s) for s in p.get("stekkers") or [])
    return (f"{p['naam']}: {p['vrij']} vrij, {p['bezet']} bezet, {p['storing']} in storing (van {p['totaal']}). "
            f"Tot {p['max_kw']} kW{', stekkers ' + stek if stek else ''}.")

TOOLS = {"laadpalen_dichtbij": dichtbij, "laadpaal_status": status}

def blok(ctx, bid):
    """Tegel en lijst: de dichtstbijzijnde vrije laadpalen volgens de instellingen."""
    loc = ctx.get("locatie")
    if not loc: return {"titel": "Laadpalen", "waarde": "geen GPS", "regels": ["Bolle weet nog niet waar hij is."]}
    ins = ctx.get("instellingen") or {}
    q = {"lat": loc["lat"], "lon": loc["lon"], "n": 4, "r": min(float(ins.get("straal_km") or 5), 50),
         "min_kw": ins.get("min_vermogen_kw", 0), "vrij": "1"}
    stek = [STEK[s] for s in ins.get("stekker") or [] if s in STEK]
    if stek: q["stekker"] = ",".join(stek)
    lp = broker("/data/laadpalen", ctx, q).get("laadpalen") or []
    if not lp: return {"titel": "Laadpalen", "waarde": "niets vrij", "regels": [f"Geen vrije paal binnen {km(q['r'])}."]}
    regels = [f"{km(p['afstand_km'])}  {p['naam'][:28]}  ({p['vrij']}/{p['totaal']} vrij, {p['max_kw']} kW)" for p in lp]
    return {"titel": "Laadpalen", "waarde": f"{km(lp[0]['afstand_km'])} vrij", "regels": regels}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self.send(200, {"ok": True}) if self.path == "/gezond" else self.send(404, {})
    def do_POST(self):
        rq = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.path.startswith("/blok/"):
            try: return self.send(200, blok(rq.get("context") or {}, self.path[6:]))
            except Exception as e: return self.send(200, {"titel": "Laadpalen", "waarde": "", "regels": [f"Nu niet op te halen ({type(e).__name__})."]})
        if self.path != "/mcp": return self.send(404, {})
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.send(200, {"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            try: tekst, fout = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {}), False
            except Exception as e: tekst, fout = f"Laadpalen zijn nu niet op te halen ({type(e).__name__}).", True
            return self.send(200, {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": tekst}], "isError": fout}})
        self.send(200, {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
