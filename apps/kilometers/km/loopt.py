"""De lopende rit: beginnen en afsluiten (één plek voor tikken, de spraaktools en het vanzelf bijhouden).

staat["loopt"] = {"t": begin, "s": "z"|"p", "b": opgegeven beginstand of None, "d": doel, "g": km gemeten,
                  "p": [lat, lon, t] laatste plek (afgerond), "va": vertreklabel, "lb": laatste keer rijdend (of None),
                  "stil": eerste keer stil na rijden (of None), "hoe": "a" | "t" | "s"}
De laatste plek staat er alleen zolang de rit loopt; een bewaarde rit heeft alleen het label van vertrek en aankomst.
"""
from . import meten, ritten as R

MIN_AUTO_KM = 0.5           # een vanzelf gemeten 'rit' korter dan dit was geen rit (verspringen, parkeergarage)

RUST_KM = 5.0               # en alleen als de eerste plek tijdens het rijden niet verder dan dit weg is
RUST_S = 12 * 3600          # de plek waar de auto stilstond, telt zo lang als vertrekpunt van een rit die vanzelf begint

def begin(data, soort, nu, p=None, hoe="t", bstand=None, doel=""):
    """Een rit begint. Vanzelf begonnen: vanaf de plek waar de auto het laatst stilstond (staat["rust"]), zodat het stuk
    tot de eerste plek tijdens het rijden ook meetelt; die plek gaat daarna weg."""
    rust = data.staat.pop("rust", None)
    vanaf = None
    if hoe == "a" and isinstance(rust, list) and len(rust) == 3 and 0 <= nu - rust[2] <= RUST_S:
        # niet als de eerste plek tijdens het rijden ver weg is (dan kwam de stilstand van de telefoon op een andere plek)
        if p is None or meten.hemelsbreed(rust[:2], p) <= RUST_KM: vanaf = rust
    l = {"t": int(nu), "s": soort, "b": bstand, "d": doel or "", "g": 0.0, "lb": None, "stil": None, "hoe": hoe,
         "va": meten.label(tuple(vanaf[:2]) if vanaf else p, data.staat.get("plekken"))}
    if vanaf: l["p"] = list(vanaf)
    meten.meet(l, p, int(nu))
    data.staat["loopt"] = l
    data.staat.pop("vraag", None)
    data.markeer()
    return l

def km_van(l): return round(float(l.get("g") or 0), 1)

def sluit(data, eind, km=None, estand=None, doel=None):
    """De lopende rit bewaren. km: de afstand (anders de gemeten); estand: de eindstand als die genoemd is.
    Geeft de bewaarde rit, of None (geen rit, of een vanzelf gemeten rit van niets: die vervalt)."""
    l = data.staat.pop("loopt", None)
    data.markeer()
    if not isinstance(l, dict): return None
    if l.get("b") is not None and estand is not None: km = estand - l["b"]
    km = km_van(l) if km is None else km
    if l.get("hoe") == "a" and km < MIN_AUTO_KM: return None
    p = l.get("p")
    naar = meten.label((p[0], p[1]) if isinstance(p, list) and len(p) == 3 else None, data.staat.get("plekken"))
    if l.get("b") is not None:
        b, e = l["b"], estand if estand is not None else int(round(l["b"] + km))
        s = data.staat.setdefault("stand", {}); s["km"] = float(e)
    else:
        b, e = R.stand_bij(data.staat, km)
    r = R.nieuw(data.nieuw_id(), l["t"], eind, l["s"], km, l.get("va", ""), naar, doel if doel else l.get("d", ""),
                l.get("hoe", "t"), b, e)
    return data.voeg_toe(r)
