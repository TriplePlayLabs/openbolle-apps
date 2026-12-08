"""De spraaktools (POST /mcp; de assistent staat nu uit, maar de tools blijven werken). Zelfde ritten als met tikken."""
import re, time
from . import loopt, ritten as R, tijd

class Ongeldig(Exception): pass    # de tekst gaat zo naar de gebruiker

def soort(x):
    s = str(x or "").strip().lower()
    if s.startswith("zak") or s in ("werk", "woon-werk", "woonwerk"): return "z"
    if s.startswith("priv"): return "p"
    raise Ongeldig("Is het een zakelijke of een privérit?")

def stand(x, wat):
    if x is None or x == "": return None
    try: n = round(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else int(re.sub(r"[ .,]", "", str(x)))
    except ValueError: raise Ongeldig(f"Ik verstond de {wat} niet. Noem hem in hele kilometers.")
    if not 0 <= n <= R.MAX_STAND: raise Ongeldig(f"Een {wat} van {n} km kan niet. Noem hem nog eens.")
    return n

def afstand(x):
    if x is None or x == "": return None
    try: km = round(float(str(x).replace(",", ".")), 1)
    except ValueError: raise Ongeldig("Ik verstond de afstand niet. Hoeveel kilometer was de rit?")
    if not 0 < km <= R.MAX_RIT_KM: raise Ongeldig(f"Een rit van {km:g} km kan ik niet noteren (tussen 0 en {R.MAX_RIT_KM} km).")
    return km

def tekstje(x): return re.sub(r"[\x00-\x1f]", "", str(x or "")).strip()[:40]

def naar(doel): return f" ({doel})" if doel else ""

def deze_maand(data):
    nu = tijd.ams()
    t = R.totalen(data.alle(), data.oud(), f"{nu.year:04d}-{nu.month:02d}")
    return f"Deze maand: {R.km_tekst(round(t[0]))} zakelijk, {R.km_tekst(round(t[1]))} privé."

def rit_start(data, ins, a):
    s, b, doel = soort(a.get("soort")), stand(a.get("beginstand"), "beginstand"), tekstje(a.get("doel"))
    if b is None: raise Ongeldig("Wat is de kilometerstand bij vertrek?")
    l = data.staat.get("loopt")
    if l: raise Ongeldig(f"Er loopt al een {R.naam(l['s'])} sinds {tijd.wanneer(l['t'])}. Sluit die eerst af met Klaar.")
    loopt.begin(data, s, time.time(), hoe="s", bstand=b, doel=doel)
    return f"Genoteerd: {R.naam(s)}{naar(doel)}, begonnen om {tijd.uur(None)} bij {b} km. Tik bij aankomst op Klaar."

def rit_einde(data, ins, a):
    e, doel = stand(a.get("eindstand"), "eindstand"), tekstje(a.get("doel"))
    if e is None: raise Ongeldig("Wat is de kilometerstand bij aankomst?")
    l = data.staat.get("loopt")
    if not l: raise Ongeldig("Er loopt geen rit. Noem de hele rit, met de afstand of met begin- en eindstand.")
    if l.get("b") is None: raise Ongeldig("Deze rit begon zonder kilometerstand. Sluit hem af met Klaar op het scherm.")
    if e < l["b"]: raise Ongeldig(f"De eindstand {e} is lager dan de beginstand {l['b']}. Noem de eindstand nog eens.")
    if e - l["b"] > R.MAX_RIT_KM: raise Ongeldig(f"Dat zou een rit van {e - l['b']} km zijn. Klopt de eindstand {e}?")
    r = loopt.sluit(data, time.time(), estand=e, doel=doel or None)
    return f"Rit afgesloten: {R.km_tekst(r[R.KM])} {R.SOORT_NAAM[r[R.SOORT]]}{naar(r[R.DOEL])}, van {r[R.BSTAND]} tot {e}. {deze_maand(data)}"

def rit_noteer(data, ins, a):
    s, doel = soort(a.get("soort")), tekstje(a.get("doel"))
    b, e = stand(a.get("beginstand"), "beginstand"), stand(a.get("eindstand"), "eindstand")
    if (b is None) != (e is None):
        if a.get("km") in (None, ""): raise Ongeldig("Ik heb de begin- en de eindstand nodig, of de afstand van de rit.")
        b = e = None
    if b is not None:
        if e < b: raise Ongeldig(f"De eindstand {e} is lager dan de beginstand {b}. Noem ze nog eens.")
        km = e - b
        if not 0 < km <= R.MAX_RIT_KM: raise Ongeldig(f"Een rit van {km} km kan ik niet noteren. Kloppen de standen?")
        data.staat.setdefault("stand", {})["km"] = float(e)
    else:
        km = afstand(a.get("km"))
        if km is None: raise Ongeldig("Hoeveel kilometer was de rit? Of noem de begin- en eindstand.")
        b, e = R.stand_bij(data.staat, km)
    nu = int(time.time())
    data.voeg_toe(R.nieuw(data.nieuw_id(), nu, nu, s, km, doel=doel, hoe="s", bstand=b, estand=e))
    van = f", van {b} tot {e}" if b is not None else ""
    return f"Genoteerd: {R.km_tekst(km)} {R.SOORT_NAAM[s]}{naar(doel)}{van}. {deze_maand(data)}"

def kilometers_overzicht(data, ins, a):
    p = str(a.get("periode") or "deze_maand")
    nu = tijd.ams()
    if p == "dit_jaar": per, wat = f"{nu.year:04d}", f"Dit jaar ({nu.year})"
    else:
        j, m = (nu.year, nu.month) if p != "vorige_maand" else ((nu.year, nu.month - 1) if nu.month > 1 else (nu.year - 1, 12))
        data.lijst(j)
        per, wat = f"{j:04d}-{m:02d}", f"{'Vorige' if p == 'vorige_maand' else 'Deze'} maand ({tijd.MAANDEN[m - 1]})"
    z, pr, nz, np_ = R.totalen(data.alle(), data.oud(), per)
    if not nz and not np_: tekst = f"{wat}: nog geen ritten genoteerd."
    else:
        tekst = (f"{wat}: zakelijk {R.km_tekst(round(z))} in {nz} {'rit' if nz == 1 else 'ritten'}, "
                 f"privé {R.km_tekst(round(pr))} in {np_} {'rit' if np_ == 1 else 'ritten'}.")
    if p == "dit_jaar" and ins.zaak: tekst += f" Met een verklaring geen privégebruik mag je hooguit {R.GRENS_PRIVE} km privé per jaar rijden."
    alle = data.alle()
    if alle:
        r = alle[-1]
        tekst += f" Laatste rit: {tijd.dag(r[R.BEGIN])}, {R.km_tekst(r[R.KM])} {R.SOORT_NAAM[r[R.SOORT]]}{naar(r[R.DOEL])}."
    l = data.staat.get("loopt")
    if l: tekst += f" Er loopt een {R.naam(l['s'])} sinds {tijd.wanneer(l['t'])}."
    return tekst

def laatste_rit_wissen(data, ins, a):
    l = data.staat.pop("loopt", None)
    if l:
        data.markeer()
        return f"De lopende {R.naam(l['s'])} (sinds {tijd.wanneer(l['t'])}) is gewist."
    alle = data.alle()
    if not alle: raise Ongeldig("Er is geen rit om te wissen.")
    r = data.wis(alle[-1][R.ID])
    R.schuif_standen(data.alle(), r[R.BEGIN], -r[R.KM], data.staat)
    return f"Gewist: de rit van {tijd.dag(r[R.BEGIN])}, {R.km_tekst(r[R.KM])} {R.SOORT_NAAM[r[R.SOORT]]}{naar(r[R.DOEL])}. {deze_maand(data)}"

TOOLS = {"rit_start": rit_start, "rit_einde": rit_einde, "rit_noteer": rit_noteer,
         "kilometers_overzicht": kilometers_overzicht, "laatste_rit_wissen": laatste_rit_wissen}
