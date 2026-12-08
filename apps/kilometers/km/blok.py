"""De schermen van Kilometers (blok v2: tot 4 schermen, alles met tikken, bij stilstand). Volgorde van voorrang:
  vraag      Wis rit: ja of nee
  plekken    Thuis en werk vastleggen (de plek van nu)
  rit        één bewaarde rit nakijken: afstand, zakelijk of privé, doel, vorige rit, wissen
  loopt      de lopende rit: Klaar, zakelijk of privé, doel, wissen
  rust       Zakelijk / Privé (zelf beginnen), het getal dat telt, de laatste ritten (schakelaar = zakelijk), totalen
Rijdend maakt het platform er één regel van (rijden: eenregel): titel, waarde en regel van het blok zelf.
Alle teksten passen in wat openBolle toont: knop 10 tekens, rij 24 (waarde 10), titel en regel 24.
"""
import time
from . import ritten as R, tijd

KIES_S, ZICHT_S, VRAAG_S = 600, 300, 120

def open_(staat, sleutel, s):
    v = staat.get(sleutel)
    return v if isinstance(v, dict) and time.time() - float(v.get("t") or 0) < s else None

def lbl(x): return x if x in ("thuis", "werk") else ("elders" if x else "?")

def rit_kort(r): return f"{tijd.DAGEN[tijd.ams(r[R.BEGIN]).weekday()]} {tijd.dag(r[R.BEGIN])} {tijd.uur(r[R.BEGIN])}"

def kort(s, n): return s if len(s) <= n else s[:n - 1].rstrip() + "."

HOE = {"a": "geschat", "t": "getikt", "s": "km-stand", "m": "oud"}

def kop(data, ins):
    """Het getal dat telt (ook de tegel op het beginscherm): auto van de zaak = privé dit jaar tegen 500 km,
    anders zakelijk deze maand met de vergoeding of aftrek."""
    nu = tijd.ams()
    alle, oud = data.alle(), data.oud()
    if ins.zaak:
        p = R.totalen(alle, oud, f"{nu.year:04d}")[1]
        rest = R.GRENS_PRIVE - p
        return {"soort": "waarde", "titel": f"Privé {nu.year}", "waarde": R.km_punt(p), "eenheid": "km",
                "meter": min(100, int(p * 100 / R.GRENS_PRIVE)),
                "regel": f"Nog {R.km_punt(rest)} km tot 500" if rest >= 0 else f"{R.km_punt(-rest)} km boven 500"}
    mnd = tijd.MAANDEN[nu.month - 1]
    z = R.totalen(alle, oud, f"{nu.year:04d}-{nu.month:02d}")[0]
    wat = "vergoeding" if ins.situatie == "eigen" else "aftrek"
    titel = f"Zakelijk {mnd}" if len(f"Zakelijk {mnd}") <= 16 else f"Zakelijk {mnd[:3]}."
    return {"soort": "waarde", "titel": titel, "waarde": R.km_punt(z), "eenheid": "km",
            "regel": f"{R.euro(z * R.tarief(nu.year))} {wat}"}

def export(data):
    nu = tijd.ams().year
    jaren = [j for j in (nu, nu - 1) if j == nu or data.lijst(j)]
    return {"tekst": "Rittenlijst (CSV)", "jaren": jaren}

def scherm_vraag(data, v):
    if v.get("id") == "loopt":
        l = data.staat.get("loopt")
        if not l: return None
        tekst, uitleg = "Deze rit wissen?", f"{R.Naam(l['s'])} sinds {tijd.wanneer(l['t'])}"
    else:
        _, r = data.vind(v.get("id"))
        if r is None: return None
        tekst, uitleg = "Rit wissen?", f"{rit_kort(r)}, {R.km_tekst(r[R.KM])}"
    return {"soort": "vraag", "titel": "Wissen", "vraag": {"tekst": tekst, "uitleg": uitleg, "ja": "Wis", "nee": "Laat",
            "actie": "wis", "ja_pictogram": "kruis", "nee_pictogram": "vink"}}

def schermen_plekken(data, nu_label):
    pl = data.staat.get("plekken") or {}
    return [{"soort": "knoppen", "titel": "Thuis en werk",
             "knoppen": [{"tekst": "Hier thuis", "actie": "plek-thuis", "pictogram": "huis"},
                         {"tekst": "Hier werk", "actie": "plek-werk", "pictogram": "pin"},
                         {"tekst": "Vergeet", "actie": "plek-wis", "pictogram": "kruis"},
                         {"tekst": "Klaar", "actie": "terug", "pictogram": "vink"}]},
            {"soort": "lijst", "titel": "Plekken", "rijen": [
                {"tekst": "Thuis", "waarde": "bewaard" if pl.get("thuis") else "nog niet", "pictogram": "huis"},
                {"tekst": "Werk", "waarde": "bewaard" if pl.get("werk") else "nog niet", "pictogram": "pin"},
                {"tekst": "Nu hier", "waarde": lbl(nu_label) if nu_label else "geen plek"}]}]

def schermen_rit(r):
    i = r[R.ID]
    titel = kort(f"{tijd.dag(r[R.BEGIN])} {tijd.uur(r[R.BEGIN])}, {R.km_tekst(r[R.KM])}", 24)
    return [{"soort": "knoppen", "titel": titel,
             "knoppen": [{"tekst": "+1 km", "actie": f"plus1-{i}"}, {"tekst": "-1 km", "actie": f"min1-{i}"},
                         {"tekst": "+10 km", "actie": f"plus10-{i}"}, {"tekst": "-10 km", "actie": f"min10-{i}"}]},
            {"soort": "knoppen", "titel": titel,
             "knoppen": [{"tekst": "Doel", "actie": f"doel-{i}", "pictogram": "pin"},
                         {"tekst": "Vorige rit", "actie": f"vorige-{i}", "pictogram": "lijst"},
                         {"tekst": "Wis rit", "actie": f"wisvraag-{i}", "pictogram": "kruis"},
                         {"tekst": "Klaar", "actie": "terug", "pictogram": "vink"}]},
            {"soort": "waarde", "titel": f"Rit {rit_kort(r)}", "waarde": f"{round(r[R.KM], 1):g}".replace(".", ","),
             "eenheid": "km", "regel": kort(f"{R.SOORT_NAAM[r[R.SOORT]].capitalize()}, {lbl(r[R.VAN])} - {lbl(r[R.NAAR])}", 24)},
            {"soort": "lijst", "titel": "Zakelijk?", "rijen": [
                {"tekst": "Zakelijk", "aan": r[R.SOORT] == "z", "actie": f"soort-{i}"},
                {"tekst": "Doel", "waarde": kort(r[R.DOEL], 10) or "geen", "actie": f"doel-{i}"},
                {"tekst": "Km-stand", "waarde": str(r[R.ESTAND]) if r[R.ESTAND] is not None else "onbekend"},
                {"tekst": "Vastgelegd", "waarde": HOE.get(r[R.HOE], "")}]}]

def schermen_loopt(l):
    km = round(float(l.get("g") or 0))
    sinds = f"{'Vanzelf, sinds' if l.get('hoe') == 'a' else 'Sinds'} {tijd.uur(l['t'])}"
    return [{"soort": "knoppen", "titel": f"{km} km",
             "knoppen": [{"tekst": "Klaar", "actie": "klaar", "pictogram": "vink"},
                         {"tekst": "Wis rit", "actie": "wisvraag-loopt", "pictogram": "kruis"}]},
            {"soort": "waarde", "titel": R.Naam(l["s"]), "waarde": str(km), "eenheid": "km", "regel": sinds},
            {"soort": "lijst", "titel": "Zakelijk?", "rijen": [
                {"tekst": "Zakelijk", "aan": l["s"] == "z", "actie": "soort-loopt"},
                {"tekst": "Doel", "waarde": kort(l.get("d") or "", 10) or "geen", "actie": "doel-loopt"}]}]

def schermen_rust(data, ins, k):
    nu = tijd.ams()
    mnd = tijd.MAANDEN[nu.month - 1]
    alle, oud = data.alle(), data.oud()
    tm, tj = R.totalen(alle, oud, f"{nu.year:04d}-{nu.month:02d}"), R.totalen(alle, oud, f"{nu.year:04d}")
    sch = [{"soort": "knoppen", "titel": "Nieuwe rit",
            "knoppen": [{"tekst": "Zakelijk", "actie": "start-z", "pictogram": "auto"},
                        {"tekst": "Privé", "actie": "start-p", "pictogram": "huis"},
                        {"tekst": "Ritten", "actie": "ritten", "pictogram": "lijst"},
                        {"tekst": "Plekken", "actie": "plekken", "pictogram": "pin"}]},
           dict(k)]
    if not alle: sch[1]["regel"] = "Nog geen ritten"
    laatste = alle[-4:][::-1]           # met schakelaar toont openBolle (en de app) geen waarde: de km staan in de tekst
    if laatste:
        sch.append({"soort": "lijst", "titel": "Zakelijk?", "rijen": [
            {"tekst": kort(f"{tijd.dag(r[R.BEGIN])}, {round(r[R.KM])} km", 24),       # kort: past op één regel op openBolle
             "aan": r[R.SOORT] == "z", "actie": f"soort-{r[R.ID]}"}
            for r in laatste]})
    sch.append({"soort": "lijst", "titel": "Overzicht", "rijen": [
        {"tekst": f"Zakelijk {mnd}", "waarde": f"{R.km_punt(tm[0])} km"},
        {"tekst": f"Privé {mnd}", "waarde": f"{R.km_punt(tm[1])} km"},
        {"tekst": f"Zakelijk {nu.year}", "waarde": f"{R.km_punt(tj[0])} km"},
        {"tekst": f"Privé {nu.year}", "waarde": f"{R.km_punt(tj[1])} km"}]})
    return sch, tm, tj

def blok(data, ins, nu_label=None):
    k = kop(data, ins)
    # titel en waarde van het blok zelf = de tegel op het beginscherm: het getal dat telt, ook als er een rit wordt
    # nagekeken of een vraag openstaat (alleen een lopende rit laat zijn eigen kilometers zien)
    basis = {"blok": "kilometers", "export": export(data), "titel": k["titel"], "waarde": f"{k['waarde']} km"}
    v = open_(data.staat, "vraag", VRAAG_S)
    if v:
        s = scherm_vraag(data, v)
        if s: return {**basis, "regels": [s["vraag"]["tekst"]], "schermen": [s]}
    if open_(data.staat, "zicht", ZICHT_S):
        return {**basis, "regels": ["Leg thuis en werk vast"],
                "schermen": schermen_plekken(data, nu_label)}
    l = data.staat.get("loopt")
    kies = open_(data.staat, "kies", KIES_S)
    if kies and not l:
        _, r = data.vind(kies.get("id"))
        if r is not None:
            return {**basis, "regels": [f"{R.Naam(r[R.SOORT])} van {rit_kort(r)}: {R.km_tekst(r[R.KM])}"], "schermen": schermen_rit(r)}
    if l:
        km = round(float(l.get("g") or 0))
        return {**basis, "titel": R.Naam(l["s"]), "waarde": f"{km} km", "regel": f"Sinds {tijd.uur(l['t'])}",
                "regels": [f"{R.Naam(l['s'])} sinds {tijd.wanneer(l['t'])}, {km} km"], "schermen": schermen_loopt(l)}
    sch, tm, tj = schermen_rust(data, ins, k)
    regels = [f"{k['titel']}: {k['waarde']} km. {k['regel']}.",
              f"Deze maand {R.km_punt(tm[0])} km zakelijk en {R.km_punt(tm[1])} km privé.",
              f"Dit jaar {R.km_punt(tj[0])} km zakelijk en {R.km_punt(tj[1])} km privé."]
    return {**basis, "titel": k["titel"], "waarde": f"{k['waarde']} km", "regel": k["regel"],
            **({"meter": k["meter"]} if "meter" in k else {}), "regels": regels, "schermen": sch}

def fout_blok():
    return {"titel": "Kilometers", "waarde": "", "regels": ["Ritten nu niet te lezen", "Probeer het zo opnieuw"],
            "kaarten": [{"titel": "Ritten nu niet te lezen", "tekst": "Probeer het zo opnieuw"}]}
