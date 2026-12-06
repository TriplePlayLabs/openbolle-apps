"""App Reisgids (protocol 1.0 van het platform): wat er te zien is bij je plek, met een kort stukje tekst, uit Wikipedia.

Voorbeeld van een app die een dienst op internet gebruikt. Het platform geeft de app alleen uitgaand verkeer via een
proxy naar de hosts in app.yaml (netwerk.uitgaand); urllib gebruikt HTTPS_PROXY vanzelf.

Wikipedia netjes behandelen (docs/BRONNEN.md van het platform, open punt 8). Er draait één container voor alle
gebruikers, dus alles hieronder is gedeeld:
  - een cache per afgeronde plek (2 decimalen, ca. 1 km) en per artikel, zeven en veertien dagen;
  - één tempo voor alle gebruikers samen: één verzoek tegelijk, hooguit één per seconde, en een plafond per uur;
  - dezelfde vraag tegelijk = één verzoek (de rest wacht op dat antwoord);
  - hapert Wikipedia of is het te druk, dan het oude antwoord uit de cache;
  - User-Agent openBolle/1.0 (+https://openbolle.nl), maxlag=5.
Uitzetten op afstand: schakelaar apps:reisgids (platform/schakel.sh); dan roept de broker deze app niet meer aan.

POST /mcp         tools/list | tools/call   (de broker zet "context" in het verzoek: locatie, afgerond op 2 decimalen)
POST /blok/buurt  het scherm: per plek een kaart met naam, afstand, een kort stukje tekst en Navigeer hierheen
GET  /gezond
"""
import json, math, os, re, threading, time, urllib.parse, urllib.request
from collections import OrderedDict
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

WIKI = "https://nl.wikipedia.org"
KOP = {"User-Agent": "openBolle/1.0 (+https://openbolle.nl)"}

# Wikipedia-teksten zijn CC BY-SA 4.0: noem de bron, link naar het artikel en noem de licentie.
LICENTIE = "CC BY-SA 4.0"
BRON = "Bron: Wikipedia"

class TeDruk(Exception):
    """Het gezamenlijke tempo naar Wikipedia is op: dan niet nog een verzoek."""

class Tempo:
    """Eén tempo voor alle gebruikers samen: één verzoek tegelijk, hooguit per_s per seconde en per_uur per uur.
    Wie langer dan max_wacht seconden zou moeten wachten, krijgt TeDruk (dan geeft de cache het oude antwoord)."""
    def __init__(self, per_s=1.0, per_uur=1500, max_wacht=1.5):
        self.tussen, self.per_uur, self.max_wacht = 1 / per_s, per_uur, max_wacht
        self.slot, self.een = threading.Lock(), threading.Lock()
        self.volgende, self.uur, self.in_uur = 0.0, 0, 0
    def __enter__(self):
        with self.slot:
            nu = time.monotonic()
            if int(nu // 3600) != self.uur: self.uur, self.in_uur = int(nu // 3600), 0
            t = max(nu, self.volgende)
            if t - nu > self.max_wacht or self.in_uur >= self.per_uur: raise TeDruk()
            self.volgende, self.in_uur = t + self.tussen, self.in_uur + 1
        time.sleep(t - nu)
        if not self.een.acquire(timeout=self.max_wacht): raise TeDruk()
        return self
    def __exit__(self, *a):
        self.een.release()

TEMPO = Tempo()

def wiki(**q):
    """Eén verzoek naar de API van Wikipedia, binnen het gezamenlijke tempo."""
    url = f"{WIKI}/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, "maxlag": 5, **q})
    for poging in (1, 2):
        with TEMPO, urllib.request.urlopen(urllib.request.Request(url, headers=KOP), timeout=2.5) as r:
            d = json.loads(r.read(400_000))
        fout = (d.get("error") or {}).get("code") if "error" in d else None
        # de zoekmachine van Wikipedia zegt vaak even "te druk" (geosearch): één keer opnieuw, binnen het tempo
        if fout == "cirrussearch-too-busy-error" and poging == 1: continue
        if fout: raise IOError(fout)                   # bv. maxlag: Wikipedia heeft het druk
        return d

class Gedeeld:
    """Cache voor alle gebruikers samen, met een vaste houdbaarheid en hooguit max_n stuks (de oudste valt eraf).
    krijg(sleutels, ophalen): wat vers is komt uit de cache; wat een ander verzoek al ophaalt, wacht daarop; de rest
    haalt dit verzoek in één keer op met ophalen(sleutels) -> {sleutel: waarde}. Lukt dat niet, dan het oude antwoord
    als dat er is, anders de fout."""
    def __init__(self, ttl, max_n, wacht_s=3.0):
        self.ttl, self.max_n, self.wacht_s = ttl, max_n, wacht_s
        self.d, self.bezig, self.slot = OrderedDict(), {}, threading.Lock()
    def krijg(self, sleutels, ophalen):
        uit, mijn, wacht, fout = {}, [], {}, None
        with self.slot:
            nu = time.time()
            for k in dict.fromkeys(sleutels):
                t = self.d.get(k)
                if t and nu - t[0] < self.ttl: uit[k] = t[1]; self.d.move_to_end(k)
                elif k in self.bezig: wacht[k] = self.bezig[k]
                else: self.bezig[k] = threading.Event(); mijn.append(k)
        if mijn:
            try: nieuw = ophalen(mijn)
            except Exception as e: nieuw, fout = {}, e
            with self.slot:
                for k in mijn:
                    if k in nieuw: self.d[k] = (time.time(), nieuw[k]); self.d.move_to_end(k)
                    self.bezig.pop(k).set()
                while len(self.d) > self.max_n: self.d.popitem(last=False)
        for ev in wacht.values(): ev.wait(self.wacht_s)
        with self.slot:
            for k in mijn + list(wacht):
                if k in self.d: uit[k] = self.d[k][1]          # vers, of oud als Wikipedia hapert
        ontbreekt = [k for k in mijn + list(wacht) if k not in uit]
        if ontbreekt: raise fout or TeDruk()
        return uit
    def een(self, k, ophalen):
        return self.krijg([k], lambda ks: {k: ophalen()})[k]

DAG = 86400
PLEKKEN = Gedeeld(7 * DAG, 2000)       # per afgeronde plek: de belangrijkste artikelen binnen 5 km
UITLEG = Gedeeld(14 * DAG, 4000)       # per artikel (pageid): de eerste zinnen
ZOEK = Gedeeld(7 * DAG, 1000)          # per onderwerp (assistent): het artikel dat erbij hoort

def artikel_url(titel):
    return f"{WIKI}/wiki/" + urllib.parse.quote(titel.replace(" ", "_"), safe="_(),'")

def plek(ctx):
    loc = ctx.get("locatie")
    if not loc: raise LookupError("geen plek")
    return round(float(loc["lat"]), 2), round(float(loc["lon"]), 2)

def afstand(lat1, lon1, lat2, lon2):
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2)); y = math.radians(lat2 - lat1)
    return 6371 * math.hypot(x, y)

def km(x):                                       # de plek is op ca. 1 km afgerond: kleinere afstanden zeggen niets
    return "dichtbij" if x < 1.5 else f"{round(x)} km"

ADRES = re.compile(r"\d+[a-z]?$|\(\d+\)$")      # "Zadelstraat 19": losse rijksmonumenten zijn zelden wat je zoekt
STRAAL_KM = 5

def plekken_bij(lat, lon):
    """De tien uitgebreidste artikelen met coördinaten binnen 5 km van de afgeronde plek (alleen wat we tonen)."""
    def ophalen():
        d = wiki(action="query", generator="geosearch", ggscoord=f"{lat}|{lon}", ggsradius=STRAAL_KM * 1000, ggslimit=60,
                 prop="info|description|coordinates", colimit="max")
        ps = [p for p in (d.get("query") or {}).get("pages", []) if p.get("coordinates") and not ADRES.search(p["title"])]
        ps.sort(key=lambda p: -p.get("length", 0))
        return [{"pageid": p.get("pageid"), "title": p["title"], "description": p.get("description") or "",
                 "lat": p["coordinates"][0]["lat"], "lon": p["coordinates"][0]["lon"]} for p in ps[:10]]
    return PLEKKEN.een(f"{lat:.2f},{lon:.2f}", ophalen)

def buurt(ctx, straal_km=STRAAL_KM, n=4):
    lat, lon = plek(ctx)
    ps = [{**p, "afstand": afstand(lat, lon, p["lat"], p["lon"])} for p in plekken_bij(lat, lon)]
    return [p for p in ps if p["afstand"] <= straal_km + 0.5][:n]

def kort_stuk(tekst, n=400):
    """Hooguit n tekens, afgebroken na een hele zin (twee tot vier zinnen uit het begin van het artikel)."""
    tekst = re.sub(r"\s+", " ", tekst or "").strip()
    if len(tekst) <= n: return tekst
    stuk = tekst[:n]
    eind = max(stuk.rfind(". "), stuk.rfind("! "), stuk.rfind("? "))
    return stuk[:eind + 1] if eind > 80 else stuk[:stuk.rfind(" ")].rstrip(",;:") + "..."

def uitleg(pageids):
    """De eerste zinnen van een paar artikelen, in één verzoek voor wat nog niet in de cache staat."""
    ids = [i for i in pageids if isinstance(i, int)]
    def ophalen(missend):
        d = wiki(action="query", pageids="|".join(map(str, missend)), prop="extracts", exintro=1, explaintext=1,
                 exsentences=4, exlimit=len(missend))
        tekst = {p.get("pageid"): kort_stuk(p.get("extract")) for p in (d.get("query") or {}).get("pages", [])}
        return {i: tekst.get(i, "") for i in missend}
    return UITLEG.krijg(ids, ophalen) if ids else {}

# ---------------------------------------------------------------- het scherm
def blok(ctx, bid):
    """Per plek één kaart: de naam, de afstand en de omschrijving (dat ziet Bolle), het begin van het artikel (alleen
    de telefoon, meteen zichtbaar), "Bron: Wikipedia" met de link naar het artikel, en Navigeer hierheen. Rijdend maakt
    het platform er één waarde van (rijden: eenregel in app.yaml): de naam en de afstand van de eerste plek."""
    def een(titel, tekst):
        return {"soort": "kaarten", "titel": "In de buurt", "waarde": titel[:24], "kaarten": [{"titel": titel, "tekst": tekst}],
                "regel": tekst[:24], "regels": [titel]}
    try: ps = buurt(ctx)
    except LookupError: return een("Plek onbekend", "Nog geen GPS")
    if not ps: return een("Niets bekends binnen 5 km", BRON)
    try: teksten = uitleg([p["pageid"] for p in ps])
    except Exception: teksten = {}                      # dan alleen de namen; de volgende keer de tekst
    kaarten = []
    for p in ps:
        k = {"titel": p["title"][:60], "tekst": (km(p["afstand"]) + (f" · {p['description']}" if p["description"] else ""))[:70],
             "bron": BRON, "bron_url": artikel_url(p["title"]),
             "naar": {"lat": p["lat"], "lon": p["lon"], "naam": p["title"][:40]}}
        if teksten.get(p["pageid"]): k["uitleg"] = teksten[p["pageid"]]
        kaarten.append(k)
    # waarde en regel: wat Bolle en de app rijdend tonen (rijden: eenregel), de naam groot en de afstand eronder;
    # zonder waarde laat Bolle rijdend niets zien. In de lijst met apps staat de waarde als tegel.
    return {"soort": "kaarten", "titel": "In de buurt", "waarde": naam_kort(ps[0]), "regel": km(ps[0]["afstand"]), "kaarten": kaarten,
            "regels": [f"{p['title']} · {km(p['afstand'])}" for p in ps] + [f"Bron: Wikipedia ({LICENTIE}), {WIKI}"]}

def naam_kort(p, n=24):
    """De naam voor rijdend (hooguit n tekens): zonder "(stad)" en dergelijke, afgebroken op een heel woord."""
    naam = re.sub(r"\s*\(.*?\)$", "", p["title"])
    if len(naam) > n:
        naam = naam[:n].rsplit(" ", 1)[0] if " " in naam[:n] else naam[:n]
        naam = re.sub(r"(\s+(van|de|het|der|den|en|in|op|aan|bij|'t))+$", "", naam).rstrip(" ,-")
    return naam

# ---------------------------------------------------------------- tools voor de assistent (niet in beeld)
def in_de_buurt(ctx, a):
    try: ps = buurt(ctx, max(1.0, min(float(a.get("km") or STRAAL_KM), STRAAL_KM)), 5)
    except LookupError: return "Bolle weet nu niet waar hij is (geen GPS)."
    if not ps: return "Er staat niets bekends op Wikipedia binnen deze afstand."
    regels = [f"{p['title']} ({km(p['afstand'])})" + (f": {p['description']}" if p["description"] else "") for p in ps]
    return ("; ".join(regels) + ". Hemelsbreed, vanaf je plek op ca. 1 km nauwkeurig. Noem er een paar kort. "
            f"Bron: Wikipedia ({LICENTIE}).")

def vertel_over(ctx, a):
    onderwerp = re.sub(r"\s+", " ", str(a.get("onderwerp") or "")).strip()[:120]
    if not onderwerp:
        try: ps = buurt(ctx, STRAAL_KM, 1)
        except LookupError: return "Bolle weet nu niet waar hij is, en er is geen onderwerp genoemd. Vraag waarover."
        if not ps: return "Er staat niets bekends op Wikipedia in de buurt."
        pageid, titel = ps[0]["pageid"], ps[0]["title"]
    else:
        def zoek():
            hits = (wiki(action="query", list="search", srsearch=onderwerp, srlimit=1, srprop="").get("query") or {}).get("search") or []
            return [hits[0].get("pageid"), hits[0]["title"]] if hits else None
        hit = ZOEK.een(onderwerp.lower(), zoek)
        if not hit: return f"Op Wikipedia staat niets over '{onderwerp}'."
        pageid, titel = hit
    tekst = uitleg([pageid]).get(pageid, "")
    if not tekst: return f"Over {titel} staat geen samenvatting op Wikipedia."
    return (f"{titel}: {tekst} (Bron: Wikipedia-artikel '{titel}', {artikel_url(titel)}, licentie {LICENTIE}.) "
            "Vertel het kort en in je eigen woorden, in twee of drie zinnen, en zeg dat het van Wikipedia komt.")

TOOLS = {"in_de_buurt": in_de_buurt, "vertel_over": vertel_over}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass                      # geen plekken of vragen in de log
    def send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self.send(200, {"ok": True}) if self.path == "/gezond" else self.send(404, {})
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 65536: return self.send(413, {})
        try: rq = json.loads(self.rfile.read(n) or b"{}")
        except ValueError: return self.send(400, {})
        if self.path.startswith("/blok/"):
            try: return self.send(200, blok(rq.get("context") or {}, self.path[6:]))
            except TeDruk: return self.send(200, {"titel": "In de buurt", "waarde": "", "regels": ["Even druk, zo weer."]})
            except Exception as e: return self.send(200, {"titel": "In de buurt", "waarde": "", "regels": [f"Nu niet op te halen ({type(e).__name__})."]})
        if self.path != "/mcp": return self.send(404, {})
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.send(200, {"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            try: tekst, fout = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {}), False
            except Exception as e: tekst, fout = f"Wikipedia is nu niet te bereiken ({type(e).__name__}).", True
            return self.send(200, {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": tekst}], "isError": fout}})
        self.send(200, {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
