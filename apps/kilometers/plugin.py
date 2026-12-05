"""App Kilometers (protocol 1.0 van het platform): zakelijke en privéritten bijhouden door te tikken.

Op het scherm van Bolle (bij stilstand): tik op Zakelijk of Privé bij vertrek en op Klaar bij aankomst. De afstand meet
de app zelf met de afgeronde plek (recht locatie:afgerond, ca. 1 km) die Bolle meestuurt als hij het scherm of de
lijst met apps ophaalt: de stukjes tussen twee plekken tellen op, alleen terwijl de auto rijdt (rit:status). Dat is een
schatting; na Klaar pas je hem aan met +1 km, -1 km, +10 km of -10 km en tik je op Bewaar.

Geen internet. Alles staat in de opslag van de broker, per installatie, onder één sleutel ("ritten"):
  {"v": 1,
   "loopt":   {"t": <epoch s>, "s": "z"|"p", "b": <beginstand of null>, "d": "<doel>",          (alleen als er een rit loopt)
               "g": <km gemeten>, "p": [lat, lon, <epoch s>] (laatste plek, afgerond),
               "k": <epoch s van Klaar>, "km": <km om te bewaren>}                               (k en km: na Klaar)
   "vraag":   {"a": "wis", "t": <epoch s>}                     (een tik op Wis rit wacht op ja of nee, 2 minuten)
   "ritten":  [["2026-11-24", "z"|"p", <begin of null>, <eind of null>, <km>, "<doel>"], ...]   (oudste eerst)
   "maanden": {"2026-11": [<km zakelijk>, <km privé>, <ritten zakelijk>, <ritten privé>], ...}}
De totalen per maand tellen apart mee, zodat ze kloppen ook als de oudste ritten wegvallen. Grenzen: hooguit
MAX_RITTEN ritten en MAX_MAANDEN maanden, en het geheel blijft onder MAX_BYTES (runtime.opslag_kb is 16).
De klok is die van Nederland (Europe/Amsterdam).

  broker  GET/PUT /plugin/v1/opslag/ritten     (recht opslag:klein, met het aanroep_token uit de context)

POST /mcp               tools/list | tools/call
POST /blok/kilometers   tegel
POST /actie             een tik op Bolle (recht vragen:stellen; nooit tijdens het rijden)
GET  /gezond
"""
import calendar, json, math, os, re, threading, time, urllib.error, urllib.request
from datetime import date, datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

BROKER = os.environ.get("BROKER_URL", "http://plugins:8000")
SLEUTEL = "ritten"
MAX_RITTEN, MAX_MAANDEN, MAX_BYTES = 100, 25, 14 * 1024
MAX_STAND, MAX_RIT_KM = 2_000_000, 2000
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
           "november", "december"]
SOORT = {"z": "zakelijk", "p": "privé"}
_slot = threading.Lock()          # lezen-aanpassen-schrijven van de opslag na elkaar

class Ongeldig(Exception): pass    # de tekst gaat zo naar de gebruiker
class BrokerFout(Exception): pass

# ---------------------------------------------------------------- tijd (Europe/Amsterdam, zonder tzdata)

def _laatste_zondag(jaar, maand):
    d = date(jaar, maand, calendar.monthrange(jaar, maand)[1])
    return d - timedelta(days=(d.weekday() + 1) % 7)

def ams(t=None):
    """Tijd in Nederland: CET, en CEST van de laatste zondag van maart tot de laatste van oktober (01:00 UTC)."""
    u = datetime.fromtimestamp(time.time() if t is None else t, timezone.utc)
    zomer_in = datetime.combine(_laatste_zondag(u.year, 3), datetime.min.time(), timezone.utc) + timedelta(hours=1)
    zomer_uit = datetime.combine(_laatste_zondag(u.year, 10), datetime.min.time(), timezone.utc) + timedelta(hours=1)
    return (u + timedelta(hours=2 if zomer_in <= u < zomer_uit else 1)).replace(tzinfo=None)

def wanneer(t):
    """'08:12' vandaag, anders '23 nov 08:12'."""
    d, nu = ams(t), ams()
    return d.strftime("%H:%M") if d.date() == nu.date() else f"{d.day} {MAANDEN[d.month - 1][:3]} {d.strftime('%H:%M')}"

def maand_van(d): return f"{d.year:04d}-{d.month:02d}"

# ---------------------------------------------------------------- opslag bij de broker

def _broker(ctx, methode, body=None):
    r = urllib.request.Request(f"{BROKER}/plugin/v1/opslag/{SLEUTEL}", data=body, method=methode,
                               headers={"Authorization": "Bearer " + str(ctx.get("aanroep_token") or ""),
                                        **({"Content-Type": "application/octet-stream"} if body is not None else {})})
    try:
        with urllib.request.urlopen(r, timeout=2) as x: return x.read()
    except urllib.error.HTTPError as e:
        if e.code == 404 and methode == "GET": return None
        raise BrokerFout(e.code)
    except OSError as e:
        raise BrokerFout(type(e).__name__)

def lees(ctx):
    b = _broker(ctx, "GET")
    try: d = json.loads(b) if b else {}
    except ValueError: d = {}
    if not isinstance(d, dict): d = {}
    d.setdefault("v", 1); d.setdefault("ritten", []); d.setdefault("maanden", {})
    return d

def bewaar(ctx, d):
    for m in sorted(d["maanden"])[:-MAX_MAANDEN]: del d["maanden"][m]
    del d["ritten"][:-MAX_RITTEN]
    b = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()
    while len(b) > MAX_BYTES and d["ritten"]:              # nooit boven runtime.opslag_kb: oudste ritten eerst weg
        d["ritten"].pop(0)
        b = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()
    _broker(ctx, "PUT", b)

def tel(d, maand, s, km, keer=1):
    t = d["maanden"].setdefault(maand, [0, 0, 0, 0])
    i = 0 if s == "z" else 1
    t[i] = round(max(0, t[i] + keer * km), 1); t[i + 2] = max(0, t[i + 2] + keer)

# ---------------------------------------------------------------- invoer

def soort(x):
    s = str(x or "").strip().lower()
    if s.startswith("zak") or s in ("werk", "woon-werk", "woonwerk"): return "z"
    if s.startswith("priv"): return "p"
    raise Ongeldig("Is het een zakelijke of een privérit?")

def stand(x, wat):
    if x is None or x == "": return None
    try: n = round(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else int(re.sub(r"[ .,]", "", str(x)))   # ook "45.230"
    except ValueError: raise Ongeldig(f"Ik verstond de {wat} niet. Noem hem in hele kilometers.")
    if not 0 <= n <= MAX_STAND: raise Ongeldig(f"Een {wat} van {n} km kan niet. Noem hem nog eens.")
    return n

def afstand(x):
    if x is None or x == "": return None
    try: km = round(float(str(x).replace(",", ".")), 1)
    except ValueError: raise Ongeldig("Ik verstond de afstand niet. Hoeveel kilometer was de rit?")
    if not 0 < km <= MAX_RIT_KM: raise Ongeldig(f"Een rit van {km:g} km kan ik niet noteren (tussen 0 en {MAX_RIT_KM} km).")
    return km

def tekstje(x):
    return re.sub(r"[\x00-\x1f]", "", str(x or "")).strip()[:40]

def laatste_stand(d):
    st = [r[3] for r in d["ritten"] if r[3] is not None]
    return max(st) if st else None

def rit(s): return "zakelijke rit" if s == "z" else "privérit"

def km_tekst(km): return f"{km:g}".replace(".", ",") + " km"

def naar(doel): return f" ({doel})" if doel else ""

def begin(l): return f", begin {l['b']}" if l.get("b") is not None else ""

def check_teller(d, begin):
    """Een waarschuwing als de beginstand lager is dan de vorige eindstand (de teller loopt niet terug)."""
    vorige = laatste_stand(d)
    return f" Let op: dat is lager dan de vorige eindstand ({vorige}). Klopt dat niet, wis de rit dan." if vorige and begin < vorige else ""

def deze_maand(d):
    t = d["maanden"].get(maand_van(ams()), [0, 0, 0, 0])
    return f"Deze maand: {km_tekst(round(t[0]))} zakelijk, {km_tekst(round(t[1]))} privé."

def voeg_toe(d, s, begin, eind, km, doel, t=None):
    nu = ams(t)
    d["ritten"].append([nu.date().isoformat(), s, begin, eind, km, doel])
    tel(d, maand_van(nu), s, km)

# ---------------------------------------------------------------- tools

def rit_start(ctx, a):
    s, b, doel = soort(a.get("soort")), stand(a.get("beginstand"), "beginstand"), tekstje(a.get("doel"))
    if b is None: raise Ongeldig("Wat is de kilometerstand bij vertrek?")
    with _slot:
        d = lees(ctx)
        if d.get("loopt"):
            l = d["loopt"]
            raise Ongeldig(f"Er loopt al een {rit(l['s'])} sinds {wanneer(l['t'])}{begin(l)}. "
                           "Sluit die eerst af met Klaar op het scherm van de app, of wis hem.")
        let_op = check_teller(d, b)
        d["loopt"] = {"t": int(time.time()), "s": s, "b": b, "d": doel}
        bewaar(ctx, d)
    return f"Genoteerd: {rit(s)}{naar(doel)}, begonnen om {ams().strftime('%H:%M')} bij {b} km.{let_op} Tik bij aankomst op Klaar in de app."

def rit_einde(ctx, a):
    e, doel = stand(a.get("eindstand"), "eindstand"), tekstje(a.get("doel"))
    if e is None: raise Ongeldig("Wat is de kilometerstand bij aankomst?")
    with _slot:
        d = lees(ctx)
        l = d.get("loopt")
        if not l: raise Ongeldig("Er loopt geen rit. Noem de hele rit, met de afstand of met begin- en eindstand.")
        if l.get("b") is None:
            raise Ongeldig("Deze rit begon zonder kilometerstand. Sluit hem af met Klaar op het scherm van de app.")
        if e < l["b"]: raise Ongeldig(f"De eindstand {e} is lager dan de beginstand {l['b']}. Noem de eindstand nog eens.")
        km = e - l["b"]
        if km > MAX_RIT_KM: raise Ongeldig(f"Dat zou een rit van {km} km zijn. Klopt de eindstand {e}? Noem hem nog eens.")
        doel = l.get("d") or doel
        voeg_toe(d, l["s"], l["b"], e, km, doel, l["t"])     # de rit telt in de maand waarin hij begon
        del d["loopt"]
        bewaar(ctx, d)
    return f"Rit afgesloten: {km_tekst(km)} {SOORT[l['s']]}{naar(doel)}, van {l['b']} tot {e}. {deze_maand(d)}"

def rit_noteer(ctx, a):
    s, doel = soort(a.get("soort")), tekstje(a.get("doel"))
    b, e = stand(a.get("beginstand"), "beginstand"), stand(a.get("eindstand"), "eindstand")
    if (b is None) != (e is None):
        if a.get("km") in (None, ""):
            raise Ongeldig("Ik heb de begin- en de eindstand nodig, of de afstand van de rit.")
        b = e = None                                        # alleen de afstand telt dan
    if b is not None:
        if e < b: raise Ongeldig(f"De eindstand {e} is lager dan de beginstand {b}. Noem ze nog eens.")
        km = e - b
        if not 0 < km <= MAX_RIT_KM: raise Ongeldig(f"Een rit van {km} km kan ik niet noteren. Kloppen de standen?")
    else:
        km = afstand(a.get("km"))
        if km is None: raise Ongeldig("Hoeveel kilometer was de rit? Of noem de begin- en eindstand.")
    with _slot:
        d = lees(ctx)
        let_op = check_teller(d, b) if b is not None else ""
        voeg_toe(d, s, b, e, km, doel)
        bewaar(ctx, d)
    van = f", van {b} tot {e}" if b is not None else ""
    return f"Genoteerd: {km_tekst(km)} {SOORT[s]}{naar(doel)}{van}.{let_op} {deze_maand(d)}"

def kilometers_overzicht(ctx, a):
    p = str(a.get("periode") or "deze_maand")
    nu = ams()
    with _slot: d = lees(ctx)
    if p == "dit_jaar":
        ms = [t for m, t in d["maanden"].items() if m.startswith(f"{nu.year:04d}-")]
        naam = f"Dit jaar ({nu.year})"
    else:
        j, m = (nu.year, nu.month) if p != "vorige_maand" else ((nu.year, nu.month - 1) if nu.month > 1 else (nu.year - 1, 12))
        ms = [d["maanden"].get(f"{j:04d}-{m:02d}", [0, 0, 0, 0])]
        naam = f"{'Deze' if p != 'vorige_maand' else 'Vorige'} maand ({MAANDEN[m - 1]})"
    z, pr, nz, np_ = (sum(t[i] for t in ms) for i in range(4))
    if not nz and not np_:
        tekst = f"{naam}: nog geen ritten genoteerd."
    else:
        tekst = (f"{naam}: zakelijk {km_tekst(round(z))} in {nz} {'rit' if nz == 1 else 'ritten'}, "
                 f"privé {km_tekst(round(pr))} in {np_} {'rit' if np_ == 1 else 'ritten'}.")
    if p == "dit_jaar" and pr:
        tekst += " Met een verklaring geen privégebruik mag je hooguit 500 km privé per jaar rijden."
    if d["ritten"]:
        r = d["ritten"][-1]
        dt = date.fromisoformat(r[0])
        tekst += f" Laatste rit: {dt.day} {MAANDEN[dt.month - 1]}, {km_tekst(r[4])} {SOORT[r[1]]}{naar(r[5])}."
    if d.get("loopt"):
        l = d["loopt"]
        tekst += f" Er loopt een {rit(l['s'])} sinds {wanneer(l['t'])}{begin(l)}."
    return tekst

def laatste_rit_wissen(ctx, a):
    with _slot:
        d = lees(ctx)
        if d.get("loopt"):
            l = d.pop("loopt")
            bewaar(ctx, d)
            return f"De lopende {rit(l['s'])} (sinds {wanneer(l['t'])}{begin(l)}) is gewist."
        if not d["ritten"]: raise Ongeldig("Er is geen rit om te wissen.")
        r = d["ritten"].pop()
        tel(d, r[0][:7], r[1], r[4], -1)
        bewaar(ctx, d)
    dt = date.fromisoformat(r[0])
    return f"Gewist: de rit van {dt.day} {MAANDEN[dt.month - 1]}, {km_tekst(r[4])} {SOORT[r[1]]}{naar(r[5])}. {deze_maand(d)}"

TOOLS = {"rit_start": rit_start, "rit_einde": rit_einde, "rit_noteer": rit_noteer,
         "kilometers_overzicht": kilometers_overzicht, "laatste_rit_wissen": laatste_rit_wissen}

def fouttekst(e):
    if isinstance(e, Ongeldig): return str(e)
    if isinstance(e, BrokerFout): return "Ik kan de ritten nu niet bewaren of lezen (geen verbinding met openBolle). Probeer het zo nog eens."
    return f"Dat lukt nu niet ({type(e).__name__})."

# ---------------------------------------------------------------- afstand meten (afgeronde plek, alleen tijdens het rijden)

MIN_STAP_KM = 0.3          # kleiner is ruis van het afronden
MAX_KMH = 200              # een sprong die sneller zou zijn, telt niet (een verkeerde plek)
VRAAG_S = 120              # zo lang wacht een tik op Wis rit op ja of nee

def plek(ctx):
    """(lat, lon) uit de context, of None (geen recht, geen GPS of onzin)."""
    l = ctx.get("locatie")
    if not isinstance(l, dict): return None
    try: lat, lon = float(l["lat"]), float(l["lon"])
    except (KeyError, TypeError, ValueError): return None
    if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180): return None
    return lat, lon

def hemelsbreed(a, b):
    """Afstand in km tussen twee plekken (haversine)."""
    f1, f2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((f2 - f1) / 2) ** 2 + math.cos(f1) * math.cos(f2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))

def meet(l, p, nu, altijd=False):
    """Telt het stuk van de vorige plek naar p op bij de lopende rit l. Geeft True als l veranderd is.
    altijd: ook als het stukje klein is (bij Klaar, de laatste plek)."""
    if p is None: return False
    vorige = l.get("p")
    if not (isinstance(vorige, list) and len(vorige) == 3):
        l["p"] = [p[0], p[1], nu]; return True
    km = hemelsbreed(vorige[:2], p)
    if km < (0.05 if altijd else MIN_STAP_KM): return False   # de vorige plek blijft staan, zodat langzaam rijden ook telt
    uren = max(0.0, nu - vorige[2]) / 3600
    if km <= uren * MAX_KMH + 1.5: l["g"] = round(float(l.get("g") or 0) + km, 2)
    l["p"] = [p[0], p[1], nu]
    return True

def meet_onderweg(ctx, d):
    """Bij het ophalen van het scherm: rijdt de auto en loopt er een rit (nog niet op Klaar getikt), tel dan het stuk
    sinds de vorige plek op. Stilstaand niet, want dan zou het verspringen van de afgeronde plek meetellen."""
    l = d.get("loopt")
    if not l or l.get("k") or ctx.get("rijdt") is False: return
    if meet(l, plek(ctx), int(time.time())): bewaar(ctx, d)

def gemeten(l): return int(round(float(l.get("g") or 0)))

# ---------------------------------------------------------------- tegel

def km_punt(km): return f"{round(km):,}".replace(",", ".") + " km"   # 1.234 km

def km_kort(km): return f"{km:g}".replace(".", ",")

def vraag_open(d):
    v = d.get("vraag")
    return isinstance(v, dict) and v.get("a") == "wis" and time.time() - float(v.get("t") or 0) < VRAAG_S

def rit_regel(r):
    dt = date.fromisoformat(r[0])
    return f"{dt.day} {MAANDEN[dt.month - 1][:3]}, {km_kort(r[4])} km {SOORT[r[1]]}"

def blok_kilometers(ctx):
    """Het scherm op Bolle (BolleOS 1.2), alles met tikken (bij stilstand):
      geen rit:   knoppen Zakelijk / Privé (/ Wis rit), dan de zakelijke km van deze maand groot, dan een overzicht
      rit loopt:  knoppen Klaar / Wis rit met de gemeten km in het midden, dan de km groot (dat ziet de bestuurder
                  tijdens het rijden: rijden: eenregel maakt er één waarde-scherm van)
      na Klaar:   knoppen Bewaar / +1 km / -1 km / +10 km, en -10 km / Wis rit
      Wis rit:    een vraag, ja of nee
    Op het beginscherm "Kilometers 1.412 km" (de waarde van het blok zelf), of de km van de lopende rit.
    De oude velden (regels) blijven voor BolleOS 1.1."""
    try:
        with _slot:
            d = lees(ctx)
            try: meet_onderweg(ctx, d)
            except BrokerFout: pass                     # dan telt dit stukje bij de volgende plek mee
    except BrokerFout:
        return {"titel": "Kilometers", "waarde": "", "regels": ["Ritten nu niet te lezen", "Probeer het zo opnieuw"],
                "kaarten": [{"titel": "Ritten nu niet te lezen", "tekst": "Probeer het zo opnieuw"}]}
    nu = ams()
    mnd = MAANDEN[nu.month - 1]
    t = d["maanden"].get(maand_van(nu), [0, 0, 0, 0])
    jaar = [x for m, x in d["maanden"].items() if m.startswith(f"{nu.year:04d}-")]
    jz, jp = sum(x[0] for x in jaar), sum(x[1] for x in jaar)
    n = t[2] + t[3]
    l = d.get("loopt")
    titel_mnd = f"Zakelijk {mnd}" if len(f"Zakelijk {mnd}") <= 16 else f"Zakelijk {mnd[:3]}."

    if vraag_open(d):
        if l: tekst, uitleg = "Deze rit wissen?", f"{rit(l['s'])[0].upper()}{rit(l['s'])[1:]} sinds {wanneer(l['t'])}"
        elif d["ritten"]: tekst, uitleg = "Laatste rit wissen?", rit_regel(d["ritten"][-1])
        else: tekst = uitleg = None
        if tekst:
            scherm = {"soort": "vraag", "titel": "Wissen",
                      "vraag": {"tekst": tekst, "uitleg": uitleg, "ja": "Wis", "nee": "Laat", "actie": "wis",
                                "ja_pictogram": "kruis", "nee_pictogram": "vink"}}
            return {"titel": "Kilometers", "waarde": "", "regels": [tekst, uitleg], "blok": "kilometers",
                    "schermen": [scherm]}

    if l and l.get("k"):                                # op Klaar getikt: afstand nakijken en bewaren
        km = int(l.get("km") or 0)
        soort_ = SOORT[l["s"]]
        sch = [{"soort": "knoppen", "titel": f"{km} km",
                "knoppen": [{"tekst": "Bewaar", "actie": "bewaar", "pictogram": "vink"},
                            {"tekst": "+1 km", "actie": "plus-1"},
                            {"tekst": "-1 km", "actie": "min-1"},
                            {"tekst": "+10 km", "actie": "plus-10"}]},
               {"soort": "knoppen", "titel": f"{km} km",
                "knoppen": [{"tekst": "-10 km", "actie": "min-10"},
                            {"tekst": "Wis rit", "actie": "wis-vraag", "pictogram": "kruis"}]},
               {"soort": "waarde", "titel": f"Rit {soort_}", "waarde": str(km), "eenheid": "km",
                "regel": "Pas aan, dan Bewaar"}]
        return {"titel": "Rit klaar", "waarde": f"{km} km",
                "regels": [f"Rit {soort_}: {km} km", "Pas de afstand aan", "en tik op Bewaar"],
                "blok": "kilometers", "schermen": sch}

    if l:                                               # de rit loopt
        km = gemeten(l)
        naam = f"{rit(l['s'])[0].upper()}{rit(l['s'])[1:]}"
        sinds = f"Sinds {wanneer(l['t'])}"
        sch = [{"soort": "knoppen", "titel": f"{km} km",
                "knoppen": [{"tekst": "Klaar", "actie": "klaar", "pictogram": "vink"},
                            {"tekst": "Wis rit", "actie": "wis-vraag", "pictogram": "kruis"}]},
               {"soort": "waarde", "titel": naam, "waarde": str(km), "eenheid": "km", "regel": sinds}]
        return {"titel": naam, "waarde": f"{km} km", "regel": sinds,
                "regels": [f"{naam} {sinds.lower()}", "Tik op Klaar bij aankomst"],
                "blok": "kilometers", "schermen": sch}

    knoppen = [{"tekst": "Zakelijk", "actie": "start-z", "pictogram": "auto"},
               {"tekst": "Privé", "actie": "start-p", "pictogram": "huis"}]
    if d["ritten"]: knoppen.append({"tekst": "Wis rit", "actie": "wis-vraag", "pictogram": "kruis"})
    sch = [{"soort": "knoppen", "titel": "Nieuwe rit", "knoppen": knoppen},
           {"soort": "waarde", "titel": titel_mnd, "waarde": km_punt(t[0])[:-3], "eenheid": "km",
            "regel": f"{n} {'rit' if n == 1 else 'ritten'}" if n else "Nog geen ritten"}]
    rijen = [{"tekst": f"Privé {mnd}", "waarde": km_punt(t[1])},
             {"tekst": f"Zakelijk {nu.year}", "waarde": km_punt(jz)},
             {"tekst": f"Privé {nu.year}", "waarde": km_punt(jp)}]
    if d["ritten"]:
        r = d["ritten"][-1]
        rijen.append({"tekst": f"Laatste rit {rit_regel(r).split(',')[0]}", "waarde": f"{km_kort(r[4])} km"})
    sch.append({"soort": "lijst", "titel": "Overzicht", "rijen": rijen})
    if n:
        regels = [f"Privé {km_punt(t[1])}", f"{n} {'rit' if n == 1 else 'ritten'} in {mnd}",
                  f"Dit jaar {km_punt(jz)} zakelijk", f"Dit jaar {km_punt(jp)} privé"]
    else:
        regels = [f"Nog geen ritten in {mnd}"]
        if jz or jp: regels += [f"Dit jaar {km_punt(jz)} zakelijk", f"Dit jaar {km_punt(jp)} privé"]
        if not d["ritten"]: regels.append("Tik op Zakelijk of Privé")
    return {"titel": titel_mnd if n else "Kilometers", "waarde": km_punt(t[0]) if n else "", "regels": regels[:6],
            "blok": "kilometers", "schermen": sch}

BLOKKEN = {"kilometers": blok_kilometers}

# ---------------------------------------------------------------- tikken (recht vragen:stellen)

STAPPEN = {"plus-1": 1, "min-1": -1, "plus-10": 10, "min-10": -10}

def actie(ctx, a):
    """Een tik op Bolle (nooit tijdens het rijden: dat weigert de broker al). Geeft de korte tekst (max. 40 tekens).
      start-z / start-p   een zakelijke of privérit begint (hier en nu, de plek is het beginpunt)
      klaar               de rit stopt: het laatste stukje telt mee, daarna nakijken
      plus-1 ... min-10   de afstand aanpassen na Klaar
      bewaar              de rit bewaren
      wis-vraag, wis      Wis rit: eerst de vraag, dan ja of nee (de lopende rit, anders de laatste)"""
    w, antw = a.get("actie") or "", a.get("antwoord") or "tik"
    nu = int(time.time())
    with _slot:
        d = lees(ctx)
        l = d.get("loopt")
        if w in ("start-z", "start-p"):
            if l: return "Er loopt al een rit"
            d.pop("vraag", None)
            d["loopt"] = l = {"t": nu, "s": w[-1], "b": None, "d": "", "g": 0}
            meet(l, plek(ctx), nu)
            bewaar(ctx, d)
            return f"{rit(l['s'])[0].upper()}{rit(l['s'])[1:]} gestart"
        if w == "klaar":
            if not l: return "Er loopt geen rit"
            if not l.get("k"):
                meet(l, plek(ctx), nu, altijd=True)
                l["k"], l["km"] = nu, min(MAX_RIT_KM, gemeten(l))
                bewaar(ctx, d)
            return f"Rit gestopt: {l['km']} km"
        if w in STAPPEN:
            if not (l and l.get("k")): return "Tik eerst op Klaar"
            l["km"] = max(0, min(MAX_RIT_KM, int(l.get("km") or 0) + STAPPEN[w]))
            bewaar(ctx, d)
            return f"{l['km']} km"
        if w == "bewaar":
            if not (l and l.get("k")): return "Tik eerst op Klaar"
            km = int(l.get("km") or 0)
            if km <= 0: return "Eerst de afstand: tik op +1 km"
            b = l.get("b")
            voeg_toe(d, l["s"], b, b + km if b is not None else None, km, l.get("d") or "", l["t"])
            del d["loopt"]
            bewaar(ctx, d)
            return f"Bewaard: {km} km {SOORT[l['s']]}"
        if w == "wis-vraag":
            if not l and not d["ritten"]: return "Er is geen rit om te wissen"
            d["vraag"] = {"a": "wis", "t": nu}
            bewaar(ctx, d)
            return "Wissen?"
        if w == "wis":
            if not vraag_open(d): return "Tik nog eens op Wis rit"
            del d["vraag"]
            if antw != "ja":
                bewaar(ctx, d)
                return "Niets gewist"
            if l:
                del d["loopt"]
                bewaar(ctx, d)
                return "De rit is gewist"
            if not d["ritten"]:
                bewaar(ctx, d)
                return "Er is geen rit om te wissen"
            r = d["ritten"].pop()
            tel(d, r[0][:7], r[1], r[4], -1)
            bewaar(ctx, d)
            return "De laatste rit is gewist"
    return "Dat ken ik niet"
# ---------------------------------------------------------------- server

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass                      # geen ritten in de log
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
            except Exception as e: return self.stuur({"titel": "Kilometers", "waarde": "", "regels": [f"Nu niet op te halen ({type(e).__name__})."]})
        if self.path == "/actie":
            try: tekst = actie(rq.get("context") or {}, {k: str(rq.get(k) or "") for k in ("blok", "actie", "antwoord")})
            except BrokerFout: tekst = "Nu niet te bewaren, probeer het zo"
            except Exception: tekst = "Dat lukt nu niet"
            return self.stuur({"tekst": tekst})
        if self.path != "/mcp": return self.stuur({}, 404)
        rid, p = rq.get("id"), rq.get("params") or {}
        if rq.get("method") == "tools/list":
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": n} for n in TOOLS]}})
        if rq.get("method") == "tools/call" and p.get("name") in TOOLS:
            try: tekst, fout = TOOLS[p["name"]](rq.get("context") or {}, p.get("arguments") or {}), False
            except Exception as e: tekst, fout = fouttekst(e), True
            return self.stuur({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": tekst}], "isError": fout}})
        self.stuur({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "onbekend"}})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("POORT") or 8080)), H).serve_forever()
