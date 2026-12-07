"""Plekken op de kaart (recht kaart:punten): wat de broker aan je app vraagt en wat hij van het antwoord overhoudt.

Dezelfde regels als de echte broker, in het klein, zodat je ze lokaal ziet (tools/controleer.py --contract en
tools/testbroker.py --punten). De broker vraagt per vak van 0,05 graden (ongeveer 5 km); je app ziet nooit waar iemand is.
"""
import math, re

SOORTEN = ("controle", "gevaar", "afsluiting", "parkeren", "plek")
WAARSCHUWT = ("controle", "gevaar", "afsluiting")      # alleen hiervoor kan Bolle waarschuwen (met kaart:waarschuwen)
VAK_GRADEN, MARGE = 0.05, 0.002
MAX_PER_VAK, GELDIG_MAX_S, TITEL, TEKST = 50, 86400, 20, 70
ID = re.compile(r"[A-Za-z0-9_.-]{1,24}")


def verzoek(lat, lon):
    """De body van POST /punten voor de plek (lat, lon): het vak, en het gebied eromheen (het vak plus één vak rondom)."""
    la, lo = math.floor(lat / VAK_GRADEN + 1e-9), math.floor(lon / VAK_GRADEN + 1e-9)
    r = lambda x: round(x * VAK_GRADEN, 2)
    return {"vak": {"lat": r(la), "lon": r(lo), "graden": VAK_GRADEN},
            "gebied": {"zuid": r(la - 1), "west": r(lo - 1), "noord": r(la + 2), "oost": r(lo + 2)}}


def getal(x):
    return type(x) in (int, float) and math.isfinite(x)


def zeef(manifest, antwoord, vraag):
    """(punten die doorkomen, redenen waarom de rest wegvalt). Een fout punt valt weg; de rest blijft."""
    if not isinstance(antwoord, dict) or not isinstance(antwoord.get("punten"), list):
        return [], ['het antwoord moet {"punten": [...]} zijn']
    soorten = set((manifest.get("punten") or {}).get("soorten") or [])
    g, goed, weg, gezien = vraag["gebied"], [], [], set()
    for n, p in enumerate(antwoord["punten"]):
        waar = f"punt {n + 1}"
        if not isinstance(p, dict): weg.append(f"{waar}: geen object"); continue
        if isinstance(p.get("id"), str): waar += f" ({p['id'][:24]})"
        if not isinstance(p.get("id"), str) or not ID.fullmatch(p["id"]): weg.append(f"{waar}: id moet 1 tot 24 tekens zijn uit A-Z a-z 0-9 _ . -")
        elif p["id"] in gezien: weg.append(f"{waar}: id staat dubbel")
        elif p.get("soort") not in SOORTEN: weg.append(f"{waar}: soort moet een van deze zijn: {', '.join(SOORTEN)}")
        elif p["soort"] not in soorten: weg.append(f"{waar}: soort {p['soort']} staat niet in punten.soorten van app.yaml")
        elif not getal(p.get("lat")) or not getal(p.get("lon")): weg.append(f"{waar}: lat en lon moeten getallen zijn (graden)")
        elif not (g["zuid"] - MARGE <= p["lat"] <= g["noord"] + MARGE and g["west"] - MARGE <= p["lon"] <= g["oost"] + MARGE):
            weg.append(f"{waar}: ligt buiten het gevraagde gebied")
        elif not getal(p.get("geldig_s")) or type(p["geldig_s"]) is bool or p["geldig_s"] < 1: weg.append(f"{waar}: geldig_s (seconden, hooguit {GELDIG_MAX_S}) is verplicht")
        elif len(goed) >= MAX_PER_VAK: weg.append(f"{waar}: meer dan {MAX_PER_VAK} punten per vak")
        else:
            gezien.add(p["id"]); goed.append(p)
    return goed, weg


def opmerkingen(punten):
    """Wat wel doorkomt maar anders wordt dan je misschien denkt."""
    uit = []
    for p in punten:
        if p["geldig_s"] > GELDIG_MAX_S: uit.append(f"{p['id']}: geldig_s wordt {GELDIG_MAX_S} (hooguit een etmaal)")
        if isinstance(p.get("titel"), str) and len(p["titel"]) > TITEL: uit.append(f"{p['id']}: titel wordt afgekapt op {TITEL} tekens")
        if isinstance(p.get("tekst"), str) and len(p["tekst"]) > TEKST: uit.append(f"{p['id']}: tekst wordt afgekapt op {TEKST} tekens")
        extra = sorted(set(p) - {"id", "lat", "lon", "soort", "titel", "tekst", "richting", "geldig_s"})
        if extra: uit.append(f"{p['id']}: {', '.join(extra)} wordt genegeerd (kleur, icoon en geluid bepaalt openBolle)")
    return uit
