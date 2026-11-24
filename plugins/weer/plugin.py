"""Plugin Weer onderweg (pluginprotocol 1.0): waarschuwingen voor de weg en het weer bij je bestemming, van Open-Meteo.

Bolle toont zelf al de temperatuur en regen over zoveel minuten. Deze plugin voegt toe wat daar niet in zit: kans op
gladheid, zware windstoten, dichte mist, onweer en hevige regen in de komende drie uur (met een melding en geluid), en
het weer in een plaats die je noemt. Uitgaand verkeer gaat via de proxy van het platform, alleen naar de hosts in
plugin.yaml (netwerk.uitgaand); urllib gebruikt HTTPS_PROXY vanzelf.

POST /mcp        tools/list | tools/call   (de broker zet "context" in het verzoek: locatie, afgerond op 2 decimalen)
POST /blok/weer  tegel
GET  /gezond
"""
import json, os, threading, time, urllib.parse, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

API = "https://api.open-meteo.com/v1/forecast"
GEO = "https://geocoding-api.open-meteo.com/v1/search"
KOP = {"User-Agent": "openBolle-plugin-weer/1.0 (https://openbolle.nl; plugins@openbolle.nl)"}
VELDEN = "temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m,wind_gusts_10m,visibility,dew_point_2m"
SLEUTELS = {"temperature_2m": "t", "apparent_temperature": "gevoel", "precipitation": "neerslag", "weather_code": "code",
            "wind_speed_10m": "wind", "wind_gusts_10m": "stoten", "visibility": "zicht", "dew_point_2m": "dauw",
            "precipitation_probability": "kans"}
_cache, _slot = {}, threading.Lock()

def haal(url, ttl=600):
    """Kleine cache in het geheugen (tien minuten voor het weer, een dag voor plaatsnamen); verder bewaart de plugin niets."""
    with _slot:
        t = _cache.get(url)
        if t and time.time() - t[0] < ttl: return t[1]
    with urllib.request.urlopen(urllib.request.Request(url, headers=KOP), timeout=3) as r:
        d = json.loads(r.read(400_000))
    with _slot:
        if len(_cache) > 300: _cache.clear()
        _cache[url] = (time.time(), d)
    return d

# ---------------------------------------------------------------- gegevens

def verwachting(lat, lon, dagen=None):
    """Nu en per uur. Zonder dagen: dit uur en de drie uur erna. Tijden zijn plaatselijk (timezone=auto)."""
    q = {"latitude": lat, "longitude": lon, "current": VELDEN, "hourly": VELDEN + ",precipitation_probability",
         "timezone": "auto", "wind_speed_unit": "kmh"}
    if dagen: q["forecast_days"] = dagen
    else: q["forecast_hours"] = 4
    d = haal(API + "?" + urllib.parse.urlencode(q))
    nu = {SLEUTELS[k]: v for k, v in (d.get("current") or {}).items() if k in SLEUTELS}
    nu["tijd"] = (d.get("current") or {}).get("time", "")
    h = d.get("hourly") or {}
    uren = [{"tijd": tijd, **{SLEUTELS[k]: h[k][i] for k in h if k in SLEUTELS}} for i, tijd in enumerate(h.get("time") or [])]
    return nu, uren

def plek(ctx):
    loc = ctx.get("locatie")
    if not loc: raise LookupError("geen plek")
    return round(float(loc["lat"]), 2), round(float(loc["lon"]), 2)

def zoek_plaats(naam):
    """Plaatsnaam naar coördinaten (GeoNames via Open-Meteo): eerst in Nederland, dan overal."""
    for land in ("NL", None):
        q = {"name": naam, "count": 1, "language": "nl", "format": "json"}
        if land: q["countryCode"] = land
        r = (haal(GEO + "?" + urllib.parse.urlencode(q), 86400).get("results") or [])
        if r: return r[0]
    return None

# ---------------------------------------------------------------- woorden

OMSCHR = {0: "helder", 1: "vrijwel helder", 2: "half bewolkt", 3: "bewolkt", 45: "mist", 48: "mist met rijp",
          51: "lichte motregen", 53: "motregen", 55: "dichte motregen", 56: "aanvriezende motregen", 57: "aanvriezende motregen",
          61: "lichte regen", 63: "regen", 65: "zware regen", 66: "ijzel", 67: "zware ijzel", 71: "lichte sneeuw",
          73: "sneeuw", 75: "zware sneeuw", 77: "korrelsneeuw", 80: "lichte buien", 81: "buien", 82: "zware buien",
          85: "sneeuwbuien", 86: "zware sneeuwbuien", 95: "onweer", 96: "onweer met hagel", 99: "zwaar onweer met hagel"}

def kort(code):                                  # één woord voor de tegel
    c = code or 0
    if c in (56, 57, 66, 67): return "ijzel"
    if c >= 95: return "onweer"
    if c >= 85 or 71 <= c <= 77: return "sneeuw"
    if c >= 80: return "buien"
    if c >= 61: return "regen"
    if c >= 51: return "motregen"
    if c >= 45: return "mist"
    if c >= 2: return "bewolkt"
    return "helder"

def graden(x): return f"{round(x)}°" if x is not None else "?"
def getal(x): return f"{x:.1f}".replace(".", ",")
def uur(tijd): return tijd[11:16]

def zicht(m):
    if m is None: return "onbekend"
    if m < 1000: return f"{int(round(m, -1))} m"
    return "meer dan 10 km" if m >= 10000 else f"{getal(m / 1000)} km"

def neerslag(u):
    mm = u.get("neerslag") or 0
    if mm >= 0.1: return f"{getal(mm)} mm neerslag"
    if (u.get("kans") or 0) >= 30: return f"droog, kans op neerslag {u['kans']}%"
    return "droog"

# ---------------------------------------------------------------- waarschuwingen

# soort: (pictogram, geluid) voor de melding; namen uit schema/bolleos.json
MELDING = {"ijzel": ("snow", "SPEECH_ICE_ON_ROAD"), "glad": ("snow", "SPEECH_SLIPPERY_ROAD"),
           "sneeuw": ("snow", "SPEECH_SNOW_ON_ROAD"), "wind": ("warn", "SPEECH_STRONG_WIND"),
           "mist": ("eye", "SPEECH_POOR_VISIBILITY"), "onweer": ("bolt", "SFX_MSG"), "regen": ("rain", "SFX_MSG")}

def gevaren(u):
    """Wat telt op de weg in één uur: [(soort, ernst 2|3, titel, toelichting)]. 3 = ernstig (rood op Bolle)."""
    g, c, t = [], u.get("code") or 0, u.get("t")
    mm, dauw, stoot, zi = u.get("neerslag") or 0, u.get("dauw"), u.get("stoten") or 0, u.get("zicht")
    if c in (56, 57, 66, 67):
        g.append(("ijzel", 3, "IJzel", "aanvriezende regen"))
    elif t is not None and t <= 1 and (mm >= 0.1 or (dauw is not None and t - dauw <= 1)):
        g.append(("glad", 2, "Kans op gladheid", f"{graden(t)}" + (", met neerslag" if mm >= 0.1 else f", dauwpunt {graden(dauw)}")))
    if c in (71, 73, 75, 77, 85, 86):
        g.append(("sneeuw", 3 if c in (75, 86) else 2, "Sneeuw", OMSCHR[c]))
    if stoot >= 75: g.append(("wind", 3, "Zeer zware windstoten", f"tot {round(stoot)} km/u"))
    elif stoot >= 60: g.append(("wind", 2, "Zware windstoten", f"tot {round(stoot)} km/u"))
    if zi is not None and zi < 200: g.append(("mist", 2, "Dichte mist", f"zicht {zicht(zi)}"))
    if c >= 95: g.append(("onweer", 3 if c in (96, 99) else 2, "Onweer", OMSCHR[c]))
    if mm >= 5 or c in (65, 82): g.append(("regen", 2, "Hevige regen", f"{getal(mm)} mm per uur"))
    return g

def waarschuw(uren, nu_tijd=None):
    """Per soort de eerste keer en het ergste: [(soort, ernst, titel, toelichting, wanneer)], ergste eerst.
    nu_tijd: het uur dat "nu" heet; None = geen tijd noemen (één uur op een gevraagd moment)."""
    per = {}
    for u in uren:
        for s, e, titel, uitleg in gevaren(u):
            wanneer = "" if nu_tijd is None else "nu" if u["tijd"][:13] == nu_tijd[:13] else f"vanaf {uur(u['tijd'])}"
            if s not in per: per[s] = [s, e, titel, uitleg, wanneer]
            elif e > per[s][1]: per[s][1:4] = [e, titel, uitleg]
    return sorted((tuple(x) for x in per.values()), key=lambda x: (-x[1], ORDE.index(x[0])))

ORDE = ["ijzel", "glad", "sneeuw", "onweer", "wind", "mist", "regen"]     # bij gelijke ernst: wat het eerst telt op de weg

def drie_uur(nu, uren):
    """Nu en de uren die nog komen, tot drie uur vooruit."""
    return [nu] + [u for u in uren if u["tijd"][:13] > nu["tijd"][:13]][:3]

def melding(w):
    if not w: return None
    s, e, titel = w[0][0], w[0][1], w[0][2]
    ic, geluid = MELDING[s]
    return {"titel": titel, "icoon": ic, "kleur": "ernstig" if e >= 3 else "gevaar", "geluid": geluid}

def zin_waarschuwingen(w):
    return "; ".join(f"{klein(titel)}{' ' + wanneer if wanneer else ''} ({uitleg})" for _, _, titel, uitleg, wanneer in w)

def klein(titel): return titel[0].lower() + titel[1:] if titel != "IJzel" else "ijzel"

def zin_nu(u):
    return (f"{graden(u.get('t'))}, voelt als {graden(u.get('gevoel'))}, {OMSCHR.get(u.get('code'), 'onbekend')}, {neerslag(u)}. "
            f"Wind {round(u.get('wind') or 0)} km/u, windstoten tot {round(u.get('stoten') or 0)}. Zicht {zicht(u.get('zicht'))}.")

def zin_uur(u):
    x = f"{uur(u['tijd'])} {graden(u.get('t'))} {OMSCHR.get(u.get('code'), '')}"
    if (u.get("neerslag") or 0) >= 0.1: x += f", {getal(u['neerslag'])} mm"
    elif (u.get("kans") or 0) >= 30: x += f", kans op neerslag {u['kans']}%"
    if (u.get("stoten") or 0) >= 50: x += f", windstoten {round(u['stoten'])}"
    if (u.get("zicht") or 1e9) < 1000: x += f", zicht {zicht(u['zicht'])}"
    return x

# ---------------------------------------------------------------- tools

GEEN_GPS = "Bolle weet nu niet waar hij is (geen GPS). Zeg dat kort."

def weer_hier(ctx, a):
    try: nu, uren = verwachting(*plek(ctx))
    except LookupError: return GEEN_GPS
    reeks = drie_uur(nu, uren)
    w = waarschuw(reeks, nu["tijd"])
    tekst = "Nu " + zin_nu(nu) + " Komende uren: " + "; ".join(zin_uur(u) for u in reeks[1:]) + "."
    if w: tekst = "Let op: " + zin_waarschuwingen(w) + ". " + tekst + " Noem de waarschuwing eerst."
    tekst += " Plek op ca. 1 km nauwkeurig. Bron: Open-Meteo."
    return {"tekst": tekst, "melding": melding(w)} if w else tekst

def waarschuwingen(ctx, a):
    try: nu, uren = verwachting(*plek(ctx))
    except LookupError: return GEEN_GPS
    w = waarschuw(drie_uur(nu, uren), nu["tijd"])
    if not w:
        return (f"Geen waarschuwingen voor de weg in de komende drie uur: geen gladheid, zware windstoten, dichte mist, "
                f"onweer of hevige regen. Nu {graden(nu.get('t'))}, {OMSCHR.get(nu.get('code'), '')}. Bron: Open-Meteo.")
    return {"tekst": "In de komende drie uur: " + zin_waarschuwingen(w) + ". Bron: Open-Meteo (verwachting, geen officiële "
                     "KNMI-waarschuwing).", "melding": melding(w)}

def plaatsnaam(p):
    naam, regio, land = p.get("name", ""), p.get("admin1") or "", p.get("country") or ""
    if p.get("country_code") != "NL" and land: return f"{naam} ({land})"
    return f"{naam} ({regio})" if regio and regio != naam else naam

def weer_daar(ctx, a):
    naam = " ".join(str(a.get("plaats") or "").split())[:80]
    if not naam: return "Er is geen plaats genoemd. Vraag welke plaats."
    p = zoek_plaats(naam)
    if not p: return f"Ik kan de plaats '{naam}' niet vinden. Vraag naar een plaatsnaam."
    nu, uren = verwachting(round(p["latitude"], 2), round(p["longitude"], 2), dagen=2)
    waar, dag = plaatsnaam(p), (a.get("dag") or "vandaag")
    datum = nu["tijd"][:10]
    if dag == "morgen":
        datum = next((u["tijd"][:10] for u in uren if u["tijd"][:10] > datum), datum)
    if a.get("uur") is not None:
        try: h = max(0, min(int(a["uur"]), 23))
        except (TypeError, ValueError): return "Dat uur begrijp ik niet; noem een uur van 0 tot 23."
        u = next((u for u in uren if u["tijd"] == f"{datum}T{h:02d}:00"), None)
        if not u: return f"Voor {waar} is er geen verwachting voor {dag} om {h} uur."
        w = waarschuw([u])
        x = f"{waar}, {dag} om {h:02d}:00: " + zin_nu(u)
        return x + (" Let op: " + zin_waarschuwingen(w) + "." if w else "") + " Bron: Open-Meteo."
    if dag == "morgen":                              # overdag, 7 tot 22 uur
        dagu = [u for u in uren if u["tijd"][:10] == datum and 7 <= int(u["tijd"][11:13]) <= 22]
        if not dagu: return f"Voor {waar} is er nog geen verwachting voor morgen."
        ts = [u["t"] for u in dagu if u.get("t") is not None]
        codes = sorted({kort(u.get("code")) for u in dagu}, key=lambda k: ["helder", "bewolkt", "mist", "motregen", "buien", "regen", "sneeuw", "ijzel", "onweer"].index(k))
        mm = sum(u.get("neerslag") or 0 for u in dagu)
        w = waarschuw(dagu, "")
        x = (f"{waar}, morgen overdag: {graden(min(ts))} tot {graden(max(ts))}, {', '.join(codes)}, "
             f"{getal(mm) + ' mm neerslag' if mm >= 0.1 else 'droog'}, windstoten tot {round(max(u.get('stoten') or 0 for u in dagu))} km/u.")
        return x + (" Let op: " + zin_waarschuwingen(w) + "." if w else "") + " Bron: Open-Meteo."
    reeks = drie_uur(nu, uren)
    w = waarschuw(reeks, nu["tijd"])
    x = f"{waar}, nu {zin_nu(nu)} Komende uren: " + "; ".join(zin_uur(u) for u in reeks[1:]) + "."
    return x + (" Let op: " + zin_waarschuwingen(w) + "." if w else "") + " Bron: Open-Meteo."

TOOLS = {"weer_hier": weer_hier, "weer_daar": weer_daar, "waarschuwingen": waarschuwingen}

# ---------------------------------------------------------------- tegel

def blok_weer(ctx):
    try: nu, uren = verwachting(*plek(ctx))
    except LookupError: return {"titel": "Weer", "waarde": "", "regels": ["Geen GPS: plek onbekend."]}
    reeks = drie_uur(nu, uren)
    w = waarschuw(reeks, nu["tijd"])
    waarde = f"{graden(nu.get('t'))} {kort(nu.get('code'))}"
    regels = [f"Let op: {klein(titel)} {wanneer}" for _, _, titel, _, wanneer in w[:2]]
    regels += [f"{uur(u['tijd'])}  {graden(u.get('t'))}  {kort(u.get('code'))}" + (f"  {getal(u['neerslag'])} mm" if (u.get("neerslag") or 0) >= 0.1 else "")
               for u in reeks[1:]]
    regels += [f"Wind {round(nu.get('wind') or 0)}, stoten {round(nu.get('stoten') or 0)} km/u", "Bron: Open-Meteo"]
    return {"titel": "Weer", "waarde": waarde if len(waarde) <= 12 else graden(nu.get("t")), "regels": regels}

BLOKKEN = {"weer": blok_weer}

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
            except Exception as e: return self.stuur({"titel": "Weer", "waarde": "", "regels": [f"Nu niet op te halen ({type(e).__name__})."]})
        if self.path != "/mcp": return self.stuur({}, 404)
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            # een tool geeft een tekst terug, of {"tekst": ..., "melding": {...}}: met meldingen:sturen toont Bolle die
            # melding na het antwoord, met geluid
            try: r, fout = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {}), False
            except Exception as e: r, fout = f"Het weer is nu niet op te halen ({type(e).__name__}).", True
            res = {"content": [{"type": "text", "text": r["tekst"] if isinstance(r, dict) else r}], "isError": fout}
            if isinstance(r, dict) and r.get("melding"): res["melding"] = r["melding"]
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": res})
        self.stuur({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
