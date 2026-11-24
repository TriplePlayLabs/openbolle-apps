"""Plugin APK & auto (pluginprotocol 1.0): APK-datum, voertuiggegevens en open terugroepacties bij een kenteken.

Bron: RDW Open Data (Socrata op opendata.rdw.nl), gratis en zonder sleutel. Datasets:
  m9d7-ebf2  Gekentekende voertuigen             merk, handelsbenaming, kleur, vervaldatum_apk, eerste toelating
  8ys7-d773  Gekentekende voertuigen brandstof   brandstof_omschrijving, uitlaatemissieniveau (euroklasse)
  t49b-isb7  Terugroep_actie_status              per kenteken: referentiecode_rdw, code_status (O = open, P = hersteld)
  j9yg-7rg9  Terugroep_actie                     per referentiecode: defect, categorie, risicobeoordeling
Internet loopt via de uitgang van het platform (HTTPS_PROXY), alleen naar opendata.rdw.nl.

POST /mcp        tools/list | tools/call   (context: instellingen.kenteken)
POST /blok/apk   tegel
GET  /gezond
"""
import calendar, json, os, re, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

RDW = "https://opendata.rdw.nl/resource"
KOP = {"Accept": "application/json", "User-Agent": "openBolle-plugin-apk/1.0 (https://openbolle.nl; plugins@openbolle.nl)"}
WAARSCHUW_DAGEN = 30
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
           "november", "december"]
_cache, _slot = {}, threading.Lock()
_pool = ThreadPoolExecutor(4)

class GeenKenteken(Exception): pass
class FoutKenteken(Exception): pass

# ---------------------------------------------------------------- tijd (Europe/Amsterdam, zonder tzdata)

def _laatste_zondag(jaar, maand):
    d = date(jaar, maand, calendar.monthrange(jaar, maand)[1])
    return d - timedelta(days=(d.weekday() + 1) % 7)

def vandaag():
    """De datum in Nederland: CET, en CEST van de laatste zondag van maart tot de laatste van oktober (01:00 UTC)."""
    u = datetime.now(timezone.utc)
    zomer_in = datetime.combine(_laatste_zondag(u.year, 3), datetime.min.time(), timezone.utc) + timedelta(hours=1)
    zomer_uit = datetime.combine(_laatste_zondag(u.year, 10), datetime.min.time(), timezone.utc) + timedelta(hours=1)
    return (u + timedelta(hours=2 if zomer_in <= u < zomer_uit else 1)).date()

# ---------------------------------------------------------------- RDW

def haal(dataset, ttl=3600, **q):
    """GET op een dataset van RDW, met een kleine cache in het geheugen (RDW ververst één keer per dag)."""
    url = f"{RDW}/{dataset}.json?" + urllib.parse.urlencode(q)
    with _slot:
        t = _cache.get(url)
        if t and time.time() - t[0] < ttl: return t[1]
    with urllib.request.urlopen(urllib.request.Request(url, headers=KOP), timeout=3) as r:
        d = json.loads(r.read(500_000))
    with _slot:
        if len(_cache) > 500: _cache.clear()
        _cache[url] = (time.time(), d)
    return d

def kenteken_van(ctx, a):
    """Het kenteken uit het argument (een andere auto, niet bewaard) of uit de instellingen. Zonder streepjes, hoofdletters."""
    ruw = str(a.get("kenteken") or "").strip() or str((ctx.get("instellingen") or {}).get("kenteken") or "").strip()
    if not ruw: raise GeenKenteken()
    k = re.sub(r"[^A-Z0-9]", "", ruw.upper())
    if not re.fullmatch(r"[A-Z0-9]{6}", k): raise FoutKenteken(ruw[:20])
    return k, bool(str(a.get("kenteken") or "").strip())

def met_streepjes(k):
    """GV123B -> GV-123-B: streepjes waar letters en cijfers wisselen (zo staat het op de plaat)."""
    delen = re.findall(r"[A-Z]+|[0-9]+", k)
    if len(delen) == 1 or [len(x) for x in delen] in ([2, 4], [4, 2]):   # bv. 12ABCD of AB1234: dan 2-2-2
        return f"{k[:2]}-{k[2:4]}-{k[4:]}"
    return "-".join(delen)

def voertuig(k):
    d = haal("m9d7-ebf2", kenteken=k)
    return d[0] if d else None

def brandstof(k):
    return sorted(haal("8ys7-d773", kenteken=k), key=lambda b: int(b.get("brandstof_volgnummer") or 9))

def open_acties(k):
    """Referentiecodes van openstaande terugroepacties (code_status O) bij dit kenteken."""
    return [r["referentiecode_rdw"] for r in haal("t49b-isb7", kenteken=k, code_status="O")
            if re.fullmatch(r"[A-Z0-9]{3,20}", str(r.get("referentiecode_rdw") or ""))]

def actie_details(codes):
    if not codes: return []
    lijst = ",".join(f"'{c}'" for c in codes[:10])      # codes komen van RDW en zijn hierboven nagekeken
    return haal("j9yg-7rg9", 86400, **{"$where": f"referentiecode_rdw in ({lijst})",
                                       "$select": "referentiecode_rdw,categorie_defect,omschrijving_defect,risicobeoordeling_rdw"})

# ---------------------------------------------------------------- tekst

def datum_van(s):
    s = str(s or "")
    return date(int(s[:4]), int(s[4:6]), int(s[6:8])) if re.fullmatch(r"\d{8}", s) else None

def lang(d): return f"{d.day} {MAANDEN[d.month - 1]} {d.year}"
def kort(d): return f"{d.day} {MAANDEN[d.month - 1][:3]} {d.year}"

def model(v):
    merk = (v.get("merk") or "").strip()
    hb = (v.get("handelsbenaming") or "").strip()
    if hb.upper().startswith(merk.upper()): hb = hb[len(merk):].strip()      # "TOYOTA YARIS" -> "YARIS"
    def mooi(t):                                       # "MERCEDES-BENZ" -> "Mercedes-Benz"; korte woorden (BMW, Q3, 6) blijven
        return " ".join(w if len(w) <= 3 or any(c.isdigit() for c in w) else "-".join(x.capitalize() for x in w.split("-"))
                        for w in t.split())
    return " ".join(x for x in (mooi(merk), mooi(hb)) if x) or "de auto"

def kleur(v):
    k = (v.get("eerste_kleur") or "").strip()
    return "" if not k or k.lower().startswith("n.v.t") or k.lower().startswith("niet") else k.lower()

def apk(v):
    """(datum, dagen) of (None, None) als de RDW geen vervaldatum heeft."""
    d = datum_van(v.get("vervaldatum_apk"))
    return (d, (d - vandaag()).days) if d else (None, None)

def eerste_zin(t, n=160):
    """De eerste zin van een omschrijving, hooguit n tekens en afgebroken op een woord."""
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    t = re.split(r"(?<=[.!?])\s", t, maxsplit=1)[0].rstrip(".")
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " ..."

def melding_voor(dagen, n_open):
    """Een melding met geluid als het dringend is; anders None."""
    if dagen is not None and dagen < 0:
        return {"titel": "APK verlopen", "icoon": "warn", "kleur": "gevaar", "geluid": "SFX_MSG"}
    if dagen is not None and dagen <= WAARSCHUW_DAGEN:
        return {"titel": "APK vandaag" if dagen == 0 else f"APK over {dagen} {'dag' if dagen == 1 else 'dagen'}",
                "icoon": "cal", "kleur": "agenda", "geluid": "SFX_AGENDA"}
    if n_open:
        return {"titel": "Open terugroepactie", "icoon": "warn", "kleur": "ernstig", "geluid": "SFX_MSG"}
    return None

def fouttekst(e):
    if isinstance(e, GeenKenteken):
        return "Er is nog geen kenteken ingesteld. Stel het in bij de instellingen van de plugin APK & auto, of noem een kenteken."
    if isinstance(e, FoutKenteken):
        return f"'{e}' is geen Nederlands kenteken. Een kenteken heeft zes letters en cijfers, bijvoorbeeld GV-123-B."
    return f"De RDW is nu niet te bereiken ({type(e).__name__}). Probeer het straks nog eens."

def niet_gevonden(k):
    return f"De RDW kent kenteken {met_streepjes(k)} niet. Klopt het kenteken?"

# ---------------------------------------------------------------- tools

def apk_status(ctx, a):
    k, ander = kenteken_van(ctx, a)
    v = voertuig(k)
    if not v: return {"tekst": niet_gevonden(k), "fout": True}
    d, n = apk(v)
    wie = f"{model(v)} ({met_streepjes(k)})" if ander else f"je {model(v)}"
    terug = (v.get("openstaande_terugroepactie_indicator") or "").lower() == "ja"
    if not d:
        tekst = f"Voor {wie} heeft de RDW geen APK-datum. Sommige voertuigen hoeven niet periodiek gekeurd te worden."
    elif n < 0:
        tekst = f"De APK van {wie} is verlopen op {lang(d)}, {-n} {'dag' if n == -1 else 'dagen'} geleden. Zonder geldige APK mag de auto niet de weg op."
    elif n == 0:
        tekst = f"De APK van {wie} verloopt vandaag ({lang(d)})."
    else:
        tekst = f"De APK van {wie} verloopt op {lang(d)}, over {n} {'dag' if n == 1 else 'dagen'}."
        if n <= WAARSCHUW_DAGEN: tekst += " Tijd om een afspraak te maken bij de garage."
    if terug: tekst += " Let op: er staat ook een terugroepactie open (vraag naar de terugroepacties voor meer)."
    m = melding_voor(n, terug)
    return {"tekst": tekst, "melding": m} if m else tekst

def auto_info(ctx, a):
    k, ander = kenteken_van(ctx, a)
    vt, bt = _pool.submit(voertuig, k), _pool.submit(brandstof, k)
    v, bs = vt.result(), bt.result()
    if not v: return {"tekst": niet_gevonden(k), "fout": True}
    delen = [f"{model(v)} ({met_streepjes(k)})"]
    if v.get("voertuigsoort") and v["voertuigsoort"] != "Personenauto": delen.append(v["voertuigsoort"].lower())
    if kleur(v): delen.append(kleur(v))
    eerste = datum_van(v.get("datum_eerste_toelating"))
    if eerste: delen.append(f"eerste toelating {lang(eerste)} (bouwjaar {eerste.year})")
    soorten = [b.get("brandstof_omschrijving", "").lower() for b in bs if b.get("brandstof_omschrijving")]
    if soorten:
        if "elektriciteit" in soorten and len(soorten) > 1:
            delen.append(f"hybride ({' en '.join(soorten)})")
        else:
            delen.append(" en ".join(soorten))
    euro = next((b.get("uitlaatemissieniveau") for b in bs if b.get("uitlaatemissieniveau")), None)
    if euro and re.match(r"EURO\s*\d", euro.upper()):
        delen.append("euroklasse " + re.match(r"EURO\s*(\d)", euro.upper()).group(1))
    d, n = apk(v)
    if d: delen.append(f"APK tot {lang(d)}" + (" (verlopen)" if n < 0 else ""))
    if (v.get("openstaande_terugroepactie_indicator") or "").lower() == "ja": delen.append("er staat een terugroepactie open")
    return ", ".join(delen) + ". Bron: RDW."

def terugroepacties(ctx, a):
    k, ander = kenteken_van(ctx, a)
    vt, ct = _pool.submit(voertuig, k), _pool.submit(open_acties, k)
    v, codes = vt.result(), ct.result()
    if not v: return {"tekst": niet_gevonden(k), "fout": True}
    wie = f"{model(v)} ({met_streepjes(k)})" if ander else f"je {model(v)}"
    if not codes: return f"Voor {wie} staat geen terugroepactie open. Bron: RDW."
    details = {x.get("referentiecode_rdw"): x for x in actie_details(codes)}
    regels, gezien = [], set()
    for c in codes:
        x = details.get(c) or {}
        oms = eerste_zin(x.get("omschrijving_defect"))
        if oms in gezien: continue                        # vaak twee acties voor hetzelfde defect (bv. Takata-airbags)
        gezien.add(oms)
        ernst = {"ERN": "ernstig", "HOO": "hoog risico", "MID": "middel risico", "LAA": "laag risico"}.get(x.get("risicobeoordeling_rdw") or "", "")
        regels.append((oms or "defect niet omschreven") + (f" ({ernst})" if ernst else ""))
    n = len(codes)
    tekst = (f"Voor {wie} {'staat' if n == 1 else 'staan'} {n} terugroepactie{'' if n == 1 else 's'} open: "
             + "; ".join(regels[:3]) + ". Maak een afspraak bij een merkdealer; het herstel is meestal gratis. Bron: RDW. Vat het kort samen.")
    return {"tekst": tekst, "melding": {"titel": "Open terugroepactie" if n == 1 else f"{n} terugroepacties open",
                                        "icoon": "warn", "kleur": "ernstig", "geluid": "SFX_MSG"}}

TOOLS = {"apk_status": apk_status, "auto_info": auto_info, "terugroepacties": terugroepacties}

# ---------------------------------------------------------------- tegel

def blok_apk(ctx):
    try: k, _ = kenteken_van(ctx, {})
    except GeenKenteken: return {"titel": "APK", "waarde": "", "regels": ["Stel je kenteken in bij de instellingen van de plugin APK & auto."]}
    except FoutKenteken as e: return {"titel": "APK", "waarde": "?", "regels": [fouttekst(e)]}
    vt, ct = _pool.submit(voertuig, k), _pool.submit(open_acties, k)
    v = vt.result()
    if not v: return {"titel": "APK", "waarde": "?", "regels": [niet_gevonden(k)]}
    try: n_open = len(ct.result())
    except Exception: n_open = None
    d, n = apk(v)
    regels = [f"{model(v)} · {met_streepjes(k)}"]
    if d: regels.insert(0, ("Verlopen op " if n < 0 else "Geldig tot ") + kort(d))
    if n_open is not None: regels.append("Geen open terugroepacties" if not n_open else f"Terugroepacties: {n_open} open")
    regels.append("Bron: RDW")
    b = {"titel": "APK", "waarde": "geen datum" if not d else "verlopen" if n < 0 else "vandaag" if n == 0 else f"nog {n} d", "regels": regels}
    if d: b["meter"] = max(0, min(100, round(n / 365 * 100)))     # deel van een jaar dat nog over is
    return b

BLOKKEN = {"apk": blok_apk}

# ---------------------------------------------------------------- server

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass                      # geen kentekens in de log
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
            except Exception as e: return self.stuur({"titel": "APK", "waarde": "", "regels": [fouttekst(e)]})
        if self.path != "/mcp": return self.stuur({}, 404)
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            # een tool geeft een tekst terug, of {"tekst", "fout", "melding"}: met meldingen:sturen toont Bolle de melding
            try: r = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {})
            except Exception as e: r = {"tekst": fouttekst(e), "fout": True}
            fout = isinstance(r, dict) and bool(r.get("fout"))
            res = {"content": [{"type": "text", "text": r["tekst"] if isinstance(r, dict) else r}], "isError": fout}
            if isinstance(r, dict) and r.get("melding") and not fout: res["melding"] = r["melding"]
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": res})
        self.stuur({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
