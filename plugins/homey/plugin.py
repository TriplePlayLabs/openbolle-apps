"""Plugin Homey (pluginprotocol 1.0): je Homey Pro bedienen via de Web API van Athom.

Inloggen doet de broker (OAuth, QR-code op Bolle). Per aanroep:
  broker  GET /plugin/v1/oauth/token                -> kortlevend Athom-token
  Athom   GET  https://api.athom.com/user/me        -> je Homeys (remoteUrl)
          POST https://api.athom.com/delegation/token?audience=homey -> JWT
  Homey   POST <remoteUrl>/api/manager/users/login {"token": JWT}    -> sessie (bewaard in het geheugen, per installatie)
Internet loopt via de uitgang van het platform (HTTPS_PROXY), alleen naar de hosts in plugin.yaml.

POST /mcp         tools/list | tools/call
POST /blok/huis   tegel
GET  /gezond
"""
import json, os, re, threading, time, unicodedata, urllib.error, urllib.parse, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

BROKER = os.environ.get("BROKER_URL", "http://plugins:8000")
ATHOM = "https://api.athom.com"
sessies = {}                     # installatie -> (homey_url, sessie, naam)
slot = threading.Lock()
BEVEILIGING = {"lock", "garagedoor", "homealarm"}

class NietGekoppeld(Exception): pass

def _json(url, methode="GET", token=None, body=None, timeout=5):
    h = {"Accept": "application/json", "User-Agent": "openbolle-homey/1"}
    if token: h["Authorization"] = "Bearer " + token
    data = None
    if body is not None: data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=data, method=methode, headers=h)
    with urllib.request.urlopen(r, timeout=timeout) as x:
        b = x.read()
        return json.loads(b) if b else None

def athom_token(ctx):
    r = urllib.request.Request(f"{BROKER}/plugin/v1/oauth/token", headers={"Authorization": "Bearer " + ctx["aanroep_token"]})
    try:
        with urllib.request.urlopen(r, timeout=8) as x: return json.load(x)["access_token"]
    except urllib.error.HTTPError as e:
        if e.code == 409: raise NietGekoppeld()
        raise

def sessie(ctx, opnieuw=False):
    iid = ctx["installatie"]
    with slot:
        if not opnieuw and iid in sessies: return sessies[iid]
    tok = athom_token(ctx)
    me = _json(f"{ATHOM}/user/me", token=tok)
    homeys = [h for h in me.get("homeys") or [] if h.get("remoteUrl")]
    if not homeys: raise RuntimeError("geen Homey bereikbaar via internet")
    h = homeys[0]
    jwt = _json(f"{ATHOM}/delegation/token?audience=homey", "POST", tok, {})
    s = _json(h["remoteUrl"].rstrip("/") + "/api/manager/users/login", "POST", body={"token": jwt})
    with slot: sessies[iid] = (h["remoteUrl"].rstrip("/"), s, h.get("name") or "Homey")
    return sessies[iid]

def homey(ctx, pad, methode="GET", body=None):
    """Aanroep op de Homey; bij een verlopen sessie één keer opnieuw inloggen."""
    for poging in (0, 1):
        url, s, _ = sessie(ctx, opnieuw=bool(poging))
        try: return _json(url + "/api/manager" + pad, methode, s, body, timeout=6)
        except urllib.error.HTTPError as e:
            if e.code != 401 or poging: raise

def norm(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\b(de|het|een|alle|lamp|lampen|licht|lichten|in|op)\b", " ", re.sub(r"[^a-z0-9 ]", " ", t)).split()

def stand(d):
    c = {k: (v or {}).get("value") for k, v in (d.get("capabilitiesObj") or {}).items()}
    s = []
    if "onoff" in c: s.append("aan" if c["onoff"] else "uit")
    if c.get("dim") is not None and c.get("onoff"): s.append(f"{round(c['dim'] * 100)}%")
    if c.get("measure_temperature") is not None: s.append(f"{c['measure_temperature']:.1f} graden".replace(".", ","))
    if c.get("target_temperature") is not None: s.append(f"ingesteld op {c['target_temperature']:g}".replace(".", ","))
    if "locked" in c: s.append("op slot" if c["locked"] else "NIET op slot")
    if "garagedoor_closed" in c: s.append("dicht" if c["garagedoor_closed"] else "OPEN")
    if c.get("homealarm_state"): s.append({"armed": "alarm aan", "disarmed": "alarm uit", "partially_armed": "alarm deels aan"}.get(c["homealarm_state"], c["homealarm_state"]))
    if c.get("alarm_contact"): s.append("open")
    return ", ".join(s)

_lees_cache = {}   # installatie -> (tijd, apparaten); de lijst is groot (honderden KB via de cloud van Athom)
_zone_cache = {}   # installatie -> (tijd, {id: naam}); kamers veranderen zelden

def lees(ctx, max_oud_s=0):
    """Alle apparaten met hun kamer. Tools vragen vers (0 s); de tegel neemt een lijst van hooguit max_oud_s oud."""
    iid = ctx.get("installatie")
    t = _lees_cache.get(iid)
    if t and max_oud_s and time.time() - t[0] < max_oud_s: return t[1]
    devs = list((homey(ctx, "/devices/device") or {}).values())
    z = _zone_cache.get(iid)
    if not z or time.time() - z[0] > 600:
        z = _zone_cache[iid] = (time.time(), {x["id"]: x["name"] for x in (homey(ctx, "/zones/zone") or {}).values()})
    for d in devs: d["_kamer"] = z[1].get(d.get("zone"), "")
    _lees_cache[iid] = (time.time(), devs)
    return devs

def zoek(devs, naam, filter=None):
    """Apparaten die bij naam passen: exacte naam, anders een kamer, anders alle woorden in naam+kamer."""
    devs = [d for d in devs if not filter or filter(d)]
    q = norm(naam)
    if not q: return [], False
    exact = [d for d in devs if norm(d["name"]) == q]
    if exact: return exact, False
    kamer = [d for d in devs if norm(d["_kamer"]) == q]
    if kamer: return kamer, True
    los = [d for d in devs if all(w in norm(d["name"] + " " + d["_kamer"]) for w in q)]
    return los, False

def apparaten(ctx, a):
    devs = lees(ctx)
    k = norm(a.get("kamer"))
    if k: devs = [d for d in devs if all(w in norm(d["_kamer"]) for w in k)]
    devs = [d for d in devs if stand(d)]
    if not devs: return "Geen apparaten gevonden" + (f" in {a['kamer']}." if k else ".")
    per = {}
    for d in sorted(devs, key=lambda d: (d["_kamer"], d["name"])): per.setdefault(d["_kamer"] or "zonder kamer", []).append(f"{d['name']} {stand(d)}")
    return " | ".join(f"{kamer}: " + "; ".join(l) for kamer, l in per.items())

def bedien(ctx, a):
    actie = a.get("actie")
    devs = lees(ctx)
    if actie == "temperatuur":
        thermo = [d for d in devs if "target_temperature" in (d.get("capabilitiesObj") or {})]
        kies, _ = zoek(thermo, a.get("apparaat"))
        if not kies and len(thermo) == 1: kies = thermo          # "de verwarming" met maar één thermostaat
        cap, waarde = "target_temperature", float(a.get("waarde") or 0)
        if not 5 <= waarde <= 30: return "Geef een temperatuur tussen 5 en 30 graden."
    else:
        kies, kamer = zoek(devs, a.get("apparaat"), lambda d: d.get("class") not in BEVEILIGING and
                           ("onoff" in (d.get("capabilitiesObj") or {}) or "dim" in (d.get("capabilitiesObj") or {})))
        if kamer: kies = [d for d in kies if d.get("class") in ("light", "socket")] or kies
        if actie == "dimmen":
            cap, waarde = "dim", max(0.0, min(1.0, float(a.get("waarde") or 0) / 100))
            kies = [d for d in kies if "dim" in (d.get("capabilitiesObj") or {})]
        else: cap, waarde = "onoff", actie == "aan"
    if not kies: return f"Ik vind geen apparaat '{a.get('apparaat')}' dat dit kan. Vraag eventueel welke apparaten er zijn."
    if len(kies) > 8: return f"Dat zijn {len(kies)} apparaten; noem een kamer of een preciezere naam."
    gelukt = []
    for d in kies:
        try: homey(ctx, f"/devices/device/{d['id']}/capability/{cap}", "PUT", {"value": waarde}); gelukt.append(d["name"])
        except Exception: pass
    if not gelukt: return "Dat lukte niet; de Homey weigerde het."
    wat = {"onoff": "aan" if waarde is True else "uit", "dim": f"op {round(waarde * 100)}%", "target_temperature": f"op {waarde:g} graden"}[cap]
    return f"Gedaan: {', '.join(gelukt)} {wat}."

def beveiliging(ctx, a):
    actie = a.get("actie")
    caps = {"op_slot": ("locked", True), "van_slot": ("locked", False), "dicht": ("garagedoor_closed", True),
            "open": ("garagedoor_closed", False), "alarm_aan": ("homealarm_state", "armed"), "alarm_uit": ("homealarm_state", "disarmed")}
    if actie not in caps: return "Onbekende actie."
    cap, waarde = caps[actie]
    kies, _ = zoek(lees(ctx), a.get("apparaat"), lambda d: cap in (d.get("capabilitiesObj") or {}))
    if len(kies) != 1: return "Ik weet niet precies welk apparaat je bedoelt; noem de naam zoals in Homey." if kies else "Dat apparaat vind ik niet."
    homey(ctx, f"/devices/device/{kies[0]['id']}/capability/{cap}", "PUT", {"value": waarde})
    return f"Gedaan: {kies[0]['name']} {actie.replace('_', ' ')}."

def flows(ctx):
    uit = []
    for pad, soort in (("/flow/flow", "flow"), ("/flow/advancedflow", "advancedflow")):
        try: lijst = (homey(ctx, pad) or {}).values()
        except urllib.error.HTTPError: continue
        uit += [(f, soort) for f in lijst if f.get("enabled", True) and f.get("triggerable", True)]
    return uit

def flow_starten(ctx, a):
    fl = flows(ctx)
    if not a.get("naam"):
        return "Flows die je kunt starten: " + ", ".join(sorted(f["name"] for f, _ in fl)[:30]) if fl else "Er zijn geen flows om te starten."
    q = norm(a["naam"])
    kies = [x for x in fl if norm(x[0]["name"]) == q] or [x for x in fl if all(w in norm(x[0]["name"]) for w in q)]
    if not kies: return f"Ik vind geen flow '{a['naam']}'."
    if len(kies) > 1: return "Welke bedoel je: " + ", ".join(f["name"] for f, _ in kies[:6]) + "?"
    f, soort = kies[0]
    homey(ctx, f"/flow/{soort}/{f['id']}/trigger", "POST", {})
    return f"Flow '{f['name']}' gestart."

def sfeer(ctx, a):
    moods = list((homey(ctx, "/moods/mood") or {}).values())
    if not a.get("naam"):
        return "Sferen: " + ", ".join(m["name"] for m in moods) if moods else "Er zijn geen sferen ingesteld."
    q = norm(a["naam"])
    kies = [m for m in moods if norm(m["name"]) == q] or [m for m in moods if all(w in norm(m["name"]) for w in q)]
    if len(kies) != 1: return "Welke sfeer bedoel je: " + ", ".join(m["name"] for m in (kies or moods)[:6]) + "?"
    homey(ctx, f"/moods/mood/{kies[0]['id']}/set", "POST", {})
    return f"Sfeer '{kies[0]['name']}' staat aan."

TOOLS = {"apparaten": apparaten, "bedien": bedien, "beveiliging": beveiliging, "flow_starten": flow_starten, "sfeer": sfeer}
KOPPELEN = "Homey is nog niet gekoppeld. Zeg: open op Bolle Menu, Plugins, Homey, en scan de QR-code met je telefoon."

def blok(ctx, bid):
    try: devs = lees(ctx, 30)
    except NietGekoppeld: return {"titel": "Huis", "waarde": "koppelen", "regels": ["Tik op Koppelen en scan de QR-code met je telefoon."]}
    aan = [d for d in devs if d.get("class") == "light" and ((d.get("capabilitiesObj") or {}).get("onoff") or {}).get("value")]
    temp = next((d["capabilitiesObj"]["measure_temperature"]["value"] for d in devs if d.get("class") == "thermostat"
                 and (d.get("capabilitiesObj") or {}).get("measure_temperature", {}).get("value") is not None), None)
    open_ = [d["name"] for d in devs if stand(d) and ("NIET op slot" in stand(d) or "OPEN" in stand(d))]
    regels = ([f"Let op: {', '.join(open_)}"] if open_ else []) + [f"{len(aan)} lampen aan"] + ([f"Binnen {temp:.1f} graden".replace(".", ",")] if temp is not None else [])
    waarde = f"{temp:.1f}°".replace(".", ",") if temp is not None else f"{len(aan)} lampen aan"
    return {"titel": sessies.get(ctx.get("installatie"), (0, 0, "Huis"))[2], "waarde": waarde, "regels": regels}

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
        ctx = rq.get("context") or {}
        if self.path.startswith("/blok/"):
            try: return self.send(200, blok(ctx, self.path[6:]))
            except Exception as e: return self.send(200, {"titel": "Huis", "waarde": "", "regels": [f"Homey nu niet bereikbaar ({type(e).__name__})."]})
        if self.path != "/mcp": return self.send(404, {})
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.send(200, {"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            try: tekst, fout = TOOLS[p["name"]](ctx, p.get("arguments") or {}), False
            except NietGekoppeld: tekst, fout = KOPPELEN, False
            except Exception as e: tekst, fout = f"De Homey is nu niet bereikbaar ({type(e).__name__}).", True
            return self.send(200, {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": tekst}], "isError": fout}})
        self.send(200, {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
