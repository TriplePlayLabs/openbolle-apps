"""Plugin Verkeer (pluginprotocol 1.0): files, incidenten en vaste flitspalen via de broker (recht data:verkeer).

Dit is ook het voorbeeld voor bouwers: een plugin praat met de spraakassistent door tools te beschrijven (plugin.yaml);
het taalmodel kiest zelf welke tool bij een vraag past. Geen vaste commando's.

POST /mcp         tools/list | tools/call   (de broker zet "context" in het verzoek: locatie, aanroep_token)
POST /blok/files  tegel en lijst
GET  /gezond
"""
import json, os, urllib.parse, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

BROKER = os.environ.get("BROKER_URL", "http://plugins:8000")
SOORT = {"flits": "flitspaal", "rood": "roodlichtcamera", "traject_begin": "begin trajectcontrole", "traject_eind": "einde trajectcontrole"}

def km(x): return f"{x:.1f}".replace(".", ",") + " km"

def broker(pad, ctx, q=None):
    url = f"{BROKER}/plugin/v1{pad}" + ("?" + urllib.parse.urlencode(q) if q else "")
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + ctx["aanroep_token"]})
    with urllib.request.urlopen(r, timeout=3) as x: return json.load(x)

def files(ctx, a):
    weg = str(a.get("weg") or "").upper().replace(" ", "")[:6]
    q = {"soort": "file", "n": 8}
    if weg: q["weg"] = weg
    d = broker("/data/verkeer", ctx, q)
    fs = d.get("meldingen") or []
    if not fs:
        return f"Geen files op de {weg}." if weg else "Er staan nu geen files in Nederland."
    kop = "" if weg else f"{d['totaal_files']} files, samen {km(d['totaal_file_km'])}. "
    return kop + "; ".join(m["tekst"] for m in fs) + ". Noem de belangrijkste kort, niet allemaal."

def in_de_buurt(ctx, a):
    loc = ctx.get("locatie")
    if not loc: return "Bolle weet nu niet waar hij is (geen GPS). Zeg dat kort."
    r = min(float(a.get("km") or 15), 50)
    d = broker("/data/verkeer", ctx, {"lat": loc["lat"], "lon": loc["lon"], "r": r, "n": 5,
                                      "soort": "file,ongeval,pech,obstakel,afsluiting"})
    ms = d.get("meldingen") or []
    if not ms: return f"Niets bijzonders binnen {km(r)}."
    return "; ".join(f"{km(m['afstand_km'])}: {m['tekst']}" for m in ms) + ". Dichtstbij eerst; noem wat ertoe doet."

def flitspalen(ctx, a):
    loc = ctx.get("locatie")
    if not loc: return "Bolle weet nu niet waar hij is (geen GPS). Zeg dat kort."
    r = min(float(a.get("km") or 5), 30)
    fs = broker("/data/flitspalen", ctx, {"lat": loc["lat"], "lon": loc["lon"], "r": r, "n": 5}).get("flitspalen") or []
    if not fs: return f"Geen vaste flitspalen of trajectcontroles bekend binnen {km(r)}. Mobiele controles staan hier niet in."
    return "; ".join(f"{SOORT.get(f['soort'], f['soort'])} op {km(f['afstand_km'])}" + (f", {f['limiet']} km/u" if f["limiet"] else "")
                     for f in fs) + ". Hemelsbreed; mobiele controles staan hier niet in."

TOOLS = {"files": files, "verkeer_in_de_buurt": in_de_buurt, "flitspalen_in_de_buurt": flitspalen}

def blok(ctx, bid):
    d = broker("/data/verkeer", ctx, {"soort": "file", "n": 6})
    fs = d.get("meldingen") or []
    if not fs: return {"titel": "Files", "waarde": "geen files", "regels": ["Er staan nu geen files."]}
    return {"titel": "Files", "waarde": f"{d['totaal_files']} · {km(d['totaal_file_km'])}", "regels": [m["tekst"] for m in fs]}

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
            except Exception as e: return self.send(200, {"titel": "Files", "waarde": "", "regels": [f"Nu niet op te halen ({type(e).__name__})."]})
        if self.path != "/mcp": return self.send(404, {})
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.send(200, {"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            try: tekst, fout = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {}), False
            except Exception as e: tekst, fout = f"Verkeersinformatie is nu niet op te halen ({type(e).__name__}).", True
            return self.send(200, {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": tekst}], "isError": fout}})
        self.send(200, {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
