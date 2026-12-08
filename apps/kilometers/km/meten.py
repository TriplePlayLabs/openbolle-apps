"""De afstand van een lopende rit schatten met de afgeronde plek (recht locatie:afgerond, ca. 1 km) die openBolle of de
telefoon meestuurt als het scherm of de lijst met apps wordt opgehaald. De stukjes tussen twee plekken tellen op.
Een schatting (rechte lijnen tussen afgeronde plekken): de gebruiker kijkt hem na."""
import math

MIN_STAP_KM = 0.3          # kleiner is ruis van het afronden
MAX_KMH = 200              # een sprong die sneller zou zijn, telt niet (een verkeerde plek)
BIJ_PLEK_KM = 1.5          # zo dichtbij thuis of werk telt als daar (de plek is afgerond op ca. 1 km)

def plek(ctx):
    """(lat, lon) uit de context, of None (geen recht, geen GPS of onzin)."""
    l = ctx.get("locatie")
    if not isinstance(l, dict): return None
    try: lat, lon = float(l["lat"]), float(l["lon"])
    except (KeyError, TypeError, ValueError): return None
    if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180): return None
    return round(lat, 2), round(lon, 2)

def hemelsbreed(a, b):
    """Afstand in km tussen twee plekken (haversine)."""
    f1, f2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((f2 - f1) / 2) ** 2 + math.cos(f1) * math.cos(f2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))

def meet(l, p, nu, altijd=False):
    """Telt het stuk van de vorige plek naar p op bij de lopende rit l. Geeft True als l veranderd is.
    altijd: ook een klein stukje (het laatste, bij stilstaan of Klaar)."""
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

def label(p, plekken):
    """'thuis' of 'werk' als p daar vlakbij is, anders '52.09,5.12', of '' zonder plek."""
    if p is None: return ""
    for naam in ("thuis", "werk"):
        q = (plekken or {}).get(naam)
        if isinstance(q, list) and len(q) == 2 and hemelsbreed(p, q) <= BIJ_PLEK_KM: return naam
    return f"{p[0]:.2f},{p[1]:.2f}"
