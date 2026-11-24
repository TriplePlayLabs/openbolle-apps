"""Plugin Tanken (pluginprotocol 1.0): tankstations in de buurt (OpenStreetMap) en de gemiddelde pompprijs (CBS).

Tankstations komen uit Overpass; zit Overpass vol of antwoordt hij niet op tijd, dan uit Nominatim (ook
OpenStreetMap, hooguit 40 stations per vraag). Prijzen: CBS-tabel 80416NED, gemiddelde pompprijs per dag, landelijk.
Prijzen per tankstation zijn geen open data; die geeft deze plugin niet. Uitgaand verkeer gaat via de proxy van het
platform, alleen naar de hosts in plugin.yaml (netwerk.uitgaand); urllib gebruikt HTTPS_PROXY vanzelf.

POST /mcp          tools/list | tools/call   (de broker zet "context" in het verzoek: locatie, afgerond op 2 decimalen)
POST /blok/tanken  tegel
GET  /gezond
"""
import json, math, os, re, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

OVERPASS = "https://overpass-api.de/api/interpreter"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
CBS = "https://opendata.cbs.nl/ODataApi/odata/80416NED/TypedDataSet"
KOP = {"User-Agent": "openBolle-plugin-tanken/1.0 (https://openbolle.nl; plugins@openbolle.nl)"}   # vragen Overpass en Nominatim
_cache, _slot = {}, threading.Lock()
_overpass_rust = [0.0]          # tot wanneer we Overpass overslaan na een fout (zit hij vol, dan niet elke vraag 4 s wachten)

class Onbereikbaar(Exception):
    """Een bron antwoordt niet; de tekst is wat Bolle zegt."""

def haal(url, ttl, timeout, data=None):
    """Kleine cache in het geheugen (tankstations en prijzen veranderen niet per minuut); verder bewaart de plugin niets.
    Niet op rekenen: de container kan elk moment opnieuw beginnen."""
    sleutel = url + "\n" + (data or "")
    with _slot:
        t = _cache.get(sleutel)
        if t and time.time() - t[0] < ttl: return t[1]
    body = urllib.parse.urlencode({"data": data}).encode() if data else None
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=KOP), timeout=timeout) as r:
        d = json.loads(r.read(2_000_000))
    with _slot:
        if len(_cache) > 200: _cache.clear()
        _cache[sleutel] = (time.time(), d)
    return d

def plek(ctx):
    loc = ctx.get("locatie")
    if not loc: raise LookupError("geen plek")
    return round(float(loc["lat"]), 2), round(float(loc["lon"]), 2)

def afstand(lat1, lon1, lat2, lon2):
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2)); y = math.radians(lat2 - lat1)
    return 6371 * math.hypot(x, y)

def km(x):                                       # de plek is op ca. 1 km afgerond: kleinere stappen zeggen niets
    return "minder dan 1 km" if x < 1 else f"ca. {round(x)} km"

# ---------------------------------------------------------------- tankstations (OpenStreetMap)

def rechthoek(lat, lon, r, raster=None):
    """Zuid, west, noord, oost rond de plek; met raster naar buiten afgerond, zodat buren dezelfde vraag (en cache) delen."""
    dlat, dlon = r / 111.2, r / (111.2 * math.cos(math.radians(lat)))
    z, w, n, o = lat - dlat, lon - dlon, lat + dlat, lon + dlon
    if raster:
        z, w = math.floor(z / raster) * raster, math.floor(w / raster) * raster
        n, o = math.ceil(n / raster) * raster, math.ceil(o / raster) * raster
    return [round(v, 3) for v in (z, w, n, o)]

def via_overpass(lat, lon, r):
    z, w, n, o = rechthoek(lat, lon, r, 0.05)
    q = f'[out:json][timeout:4];nwr["amenity"="fuel"]({z},{w},{n},{o});out center tags;'
    d = haal(OVERPASS, 6 * 3600, 4, q)
    uit = []
    for e in d.get("elements") or []:
        c = e if "lat" in e else e.get("center") or {}
        if "lat" in c: uit.append({"lat": c["lat"], "lon": c["lon"], "tags": e.get("tags") or {}})
    return uit

def via_nominatim(lat, lon, r):
    z, w, n, o = rechthoek(lat, lon, min(r, 6))       # hooguit 40 antwoorden: liever een kleiner vak
    q = {"amenity": "fuel", "viewbox": f"{w},{n},{o},{z}", "bounded": 1, "format": "jsonv2", "extratags": 1,
         "addressdetails": 1, "limit": 40}
    uit = []
    for e in haal(NOMINATIM + "?" + urllib.parse.urlencode(q), 6 * 3600, 3):
        a = e.get("address") or {}
        tags = {**(e.get("extratags") or {}), "name": e.get("name") or ""}
        if a.get("road"): tags.setdefault("addr:street", a["road"])
        uit.append({"lat": float(e["lat"]), "lon": float(e["lon"]), "tags": tags})
    return uit

BRANDSTOF = {"euro95": ("fuel:octane_95", "fuel:e10", "fuel:e5"), "superplus": ("fuel:octane_98",), "diesel": ("fuel:diesel",),
             "lpg": ("fuel:lpg",), "cng": ("fuel:cng",), "e85": ("fuel:e85",), "adblue": ("fuel:adblue",),
             "waterstof": ("fuel:h70", "fuel:h35", "fuel:hydrogen")}
NAAM_BRANDSTOF = {"euro95": "Euro95", "superplus": "Super Plus", "diesel": "diesel", "lpg": "lpg", "cng": "aardgas (CNG)",
                  "e85": "E85", "adblue": "AdBlue", "waterstof": "waterstof"}

def stations(ctx, r=5.0, brandstof=None):
    """Dichtstbijzijnde eerst. Overpass; bij een fout of time-out Nominatim; lukt geen van beide, dan Onbereikbaar."""
    lat, lon = plek(ctx)
    try:
        if time.time() < _overpass_rust[0]: raise TimeoutError("Overpass rust")
        ruw = via_overpass(lat, lon, r)
    except Exception:
        _overpass_rust[0] = max(_overpass_rust[0], time.time() + 600)
        try: ruw = via_nominatim(lat, lon, r)
        except Exception: raise Onbereikbaar("De kaart met tankstations (OpenStreetMap) is nu niet te bereiken. Zeg dat kort; het lukt zo misschien wel.")
    uit = []
    for s in ruw:
        t = s["tags"]
        if t.get("access") in ("private", "no") or t.get("disused") == "yes": continue
        if brandstof and not any(t.get(k) == "yes" for k in BRANDSTOF[brandstof]): continue
        s["afstand"] = afstand(lat, lon, s["lat"], s["lon"])
        if s["afstand"] <= r: uit.append(s)
    return sorted(uit, key=lambda s: s["afstand"])

def naam(t, straat=True):
    n = (t.get("name") or t.get("brand") or t.get("operator") or "Tankstation").strip()
    merk = (t.get("brand") or "").strip()
    if merk and merk.lower() not in n.lower(): n = f"{merk} {n}"
    return f"{n}, {t['addr:street']}" if straat and t.get("addr:street") and t["addr:street"].lower() not in n.lower() else n

# ---------------------------------------------------------------- openingstijden (eenvoudige opening_hours)

DAGEN = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
DEEL = re.compile(r"^(?:(?P<dagen>[A-Za-z][A-Za-z ,-]*?)\s+)?(?P<tijden>off|closed|\d{1,2}:\d\d-\d{1,2}:\d\d(?:\s*,\s*\d{1,2}:\d\d-\d{1,2}:\d\d)*)$")

def amsterdam():
    """Tijd in Nederland zonder tzdata: zomertijd van de laatste zondag van maart tot die van oktober, 01:00 UTC."""
    u = datetime.now(timezone.utc)
    def omslag(maand):
        d = datetime(u.year, maand, 31, 1, tzinfo=timezone.utc)
        return d - timedelta(days=(d.weekday() + 1) % 7)
    return u + timedelta(hours=2 if omslag(3) <= u < omslag(10) else 1)

def dagenlijst(s):
    uit = []
    for x in s.replace(" ", "").split(","):
        if x == "PH": continue                       # feestdagen kennen we niet: die regel slaan we over
        a, _, b = x.partition("-")
        if a not in DAGEN or (b and b not in DAGEN): return None
        i, j = DAGEN.index(a), DAGEN.index(b or a)
        uit += [(i + k) % 7 for k in range((j - i) % 7 + 1)]
    return uit

def lees_uren(oh):
    """{dag: [(begin, eind) in minuten]} of None als het te ingewikkeld is. Latere regels gaan voor."""
    oh = re.sub(r"(?<=\d)\s*,\s*(?=(?:Mo|Tu|We|Th|Fr|Sa|Su|PH)\b)", ";", oh.strip())
    week = {}
    for deel in (d.strip() for d in oh.split(";")):
        if not deel: continue
        if deel == "24/7": week.update({d: [(0, 1440)] for d in range(7)}); continue
        m = DEEL.match(deel)
        if not m: return None
        dagen = dagenlijst(m["dagen"]) if m["dagen"] else list(range(7))
        if dagen is None: return None
        spans = []
        if m["tijden"] not in ("off", "closed"):
            for x in m["tijden"].split(","):
                a, b = x.strip().split("-")
                b1, e1 = int(a[:-3]) * 60 + int(a[-2:]), int(b[:-3]) * 60 + int(b[-2:])
                spans.append((b1, e1 if e1 > b1 else e1 + 1440))    # 22:00-06:00 loopt door na middernacht
        for d in dagen: week[d] = spans
    return week

def open_nu(oh, nu=None):
    """(True/False, "open tot 22:00") of (None, ruwe tekst) als we het niet kunnen lezen."""
    if not oh: return None, ""
    week = lees_uren(oh)
    if week is None: return None, oh[:40]
    nu = nu or amsterdam()
    d, m = nu.weekday(), nu.hour * 60 + nu.minute
    if week.get(d) == [(0, 1440)]: return True, "24 uur open"
    for b, e in week.get((d - 1) % 7, []):
        if e > 1440 and m < e - 1440: return True, f"open tot {(e - 1440) // 60:02d}:{e % 60:02d}"
    for b, e in week.get(d, []):
        if b <= m < e: return True, f"open tot {(e % 1440) // 60:02d}:{e % 60:02d}"
    if not week: return None, oh[:40]
    later = [b for b, e in week.get(d, []) if b > m]
    if not week.get(d): return False, "vandaag dicht"
    return False, f"dicht, open om {min(later) // 60:02d}:{min(later) % 60:02d}" if later else "nu dicht"

# ---------------------------------------------------------------- prijzen (CBS 80416NED)

VELD = {"euro95": "BenzineEuro95_1", "diesel": "Diesel_2", "lpg": "Lpg_3"}
MAAND = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"]

def prijzen():
    """(laatste dag, rij van die dag, rij van een week eerder of None). CBS werkt de tabel ongeveer elke week bij."""
    sinds = (date.today() - timedelta(days=40)).strftime("%Y%m%d")
    url = (CBS + "?$filter=" + urllib.parse.quote(f"Perioden ge '{sinds}'") +
           "&$select=" + urllib.parse.quote("Perioden," + ",".join(VELD.values()), safe=","))
    try: rijen = haal(url, 3 * 3600, 3).get("value") or []
    except Exception: raise Onbereikbaar("De prijzen van het CBS zijn nu niet op te halen. Zeg dat kort.")
    rijen = sorted((r for r in rijen if r.get(VELD["euro95"])), key=lambda r: r["Perioden"])
    if not rijen: raise Onbereikbaar("Het CBS heeft geen recente pompprijzen. Zeg dat kort.")
    laatst = rijen[-1]
    dag = datetime.strptime(laatst["Perioden"][:8], "%Y%m%d").date()
    grens = (dag - timedelta(days=7)).strftime("%Y%m%d")
    eerder = next((r for r in reversed(rijen) if r["Perioden"][:8] <= grens), None)
    return dag, laatst, eerder

def euro(x): return f"{x:.2f}".replace(".", ",")
def datum(d): return f"{d.day} {MAAND[d.month - 1]}"

def verschil(nu, toen):
    c = round((nu - toen) * 100)
    return "gelijk aan een week eerder" if c == 0 else f"{abs(c)} cent {'duurder' if c > 0 else 'goedkoper'} dan een week eerder"

# ---------------------------------------------------------------- tools

GEEN_GPS = "Bolle weet nu niet waar hij is (geen GPS). Zeg dat kort."

def tankstations(ctx, a):
    try: r = max(1.0, min(float(a.get("km") or 5), 15))
    except (TypeError, ValueError): r = 5.0
    bs = a.get("brandstof") if a.get("brandstof") in BRANDSTOF else None
    try: ss = stations(ctx, r, bs)
    except LookupError: return GEEN_GPS
    met = f" met {NAAM_BRANDSTOF[bs]}" if bs else ""
    if not ss:
        extra = " Niet elk station heeft zijn brandstoffen in OpenStreetMap staan." if bs else ""
        return f"Geen tankstations{met} binnen {round(r)} km gevonden in OpenStreetMap.{extra}"
    regels = []
    for s in ss[:3]:
        _, open_tekst = open_nu(s["tags"].get("opening_hours"))
        regels.append(f"{naam(s['tags'])}, {km(s['afstand'])}" + (f", {open_tekst}" if open_tekst else ""))
    return (f"Tankstations{met}, dichtstbij eerst (hemelsbreed, plek op ca. 1 km): " + "; ".join(regels) +
            f". {len(ss)} binnen {round(r)} km. Noem de eerste kort; de rest alleen als ernaar gevraagd wordt. "
            "Prijzen per station zijn niet bekend. Bron: OpenStreetMap.")

def brandstofprijs(ctx, a):
    dag, rij, eerder = prijzen()
    soorten = [a["brandstof"]] if a.get("brandstof") in VELD else list(VELD)
    delen = []
    for s in soorten:
        p = rij.get(VELD[s])
        if p is None: continue
        x = f"{NAAM_BRANDSTOF[s]} {euro(p)}"
        if eerder and eerder.get(VELD[s]): x += f" ({verschil(p, eerder[VELD[s]])})"
        delen.append(x)
    return (f"Gemiddelde pompprijs in Nederland op {datum(dag)} (CBS), in euro per liter: " + "; ".join(delen) + ". "
            "Landelijk gemiddelde; prijzen per tankstation zijn geen open data. Aan de snelweg meestal duurder, "
            "bij onbemande stations meestal goedkoper.")

TOOLS = {"tankstations": tankstations, "brandstofprijs": brandstofprijs}

# ---------------------------------------------------------------- tegel

def blok_tanken(ctx):
    keuze = (ctx.get("instellingen") or {}).get("brandstof")
    keuze = keuze if keuze in VELD else "euro95"
    with ThreadPoolExecutor(2) as pool:                    # prijs en stations tegelijk: samen binnen de tijdslimiet
        fp = pool.submit(prijzen)
        fs = pool.submit(stations, ctx, 5.0, "lpg" if keuze == "lpg" else None)
        try: dag, rij, _ = fp.result(); prijs = rij.get(VELD[keuze])
        except Exception: dag, prijs = None, None
        try: ss, fout = fs.result(), None
        except LookupError: ss, fout = [], "Geen GPS: plek onbekend."
        except Exception: ss, fout = [], "Stations nu niet op te halen."
    regels = [fout] if fout else []
    for s in ss[:3]:
        ok, open_tekst = open_nu(s["tags"].get("opening_hours"))
        regels.append(f"{round(s['afstand']) or '<1'} km  {naam(s['tags'], False)[:22]}" + ("" if ok is None else "  open" if ok else "  dicht"))
    if not ss and not fout: regels.append("Geen station binnen 5 km.")
    if prijs: regels.append(f"Gem. {NAAM_BRANDSTOF[keuze]} NL {datum(dag)} (CBS)")
    waarde = f"€{euro(prijs)} {NAAM_BRANDSTOF[keuze]}" if prijs else (f"{round(ss[0]['afstand']) or '<1'} km" if ss else "")
    return {"titel": "Tanken", "waarde": waarde[:12], "regels": regels}

BLOKKEN = {"tanken": blok_tanken}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass                      # geen plekken of vragen in de log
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
            except Exception as e: return self.stuur({"titel": "Tanken", "waarde": "", "regels": [f"Nu niet op te halen ({type(e).__name__})."]})
        if self.path != "/mcp": return self.stuur({}, 404)
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            try: tekst, fout = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {}), False
            except Onbereikbaar as e: tekst, fout = str(e), True
            except Exception as e: tekst, fout = f"Dat lukt nu niet ({type(e).__name__}).", True
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": tekst}], "isError": fout}})
        self.stuur({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
