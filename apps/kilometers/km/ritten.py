"""De ritten zelf: hoe een rit eruitziet, en de pure regels (zakelijk of privé, afstand, doel, kilometerstand, totalen).

Een rit is een lijst (kort, zodat een heel jaar in de opslag past):
  [id, begin, eind, soort, km, beginstand, eindstand, van, naar, doel, hoe]
    begin, eind   epoch-seconden; de rit telt in de maand en het jaar waarin hij begon (Nederlandse tijd)
    soort         "z" zakelijk of "p" privé
    km            afstand in km (1 decimaal)
    beginstand, eindstand   kilometerstand in hele km, of None als die niet bekend is
    van, naar     "thuis", "werk", "52.09,5.12" (afgerond op ca. 1 km) of ""
    doel          korte tekst (doel of route), of ""
    hoe           "a" vanzelf gemeten (geschat), "t" met tikken, "s" met de kilometerstand, "m" overgezet uit versie 1
Geen I/O hier: opslag.py leest en schrijft, de rest roept deze functies aan.
"""
from . import tijd

ID, BEGIN, EIND, SOORT, KM, BSTAND, ESTAND, VAN, NAAR, DOEL, HOE = range(11)
SOORT_NAAM = {"z": "zakelijk", "p": "privé"}
MAX_RIT_KM, MAX_STAND = 2000, 2_000_000
WOON_WERK = "Woon-werk"

def nieuw(rid, begin, eind, soort, km, van="", naar="", doel="", hoe="t", bstand=None, estand=None):
    r = [rid, int(begin), int(eind), soort, round(max(0.0, min(MAX_RIT_KM, float(km))), 1), bstand, estand,
         van or "", naar or "", doel or "", hoe]
    if not r[DOEL] and {r[VAN], r[NAAR]} == {"thuis", "werk"}: r[DOEL] = WOON_WERK   # telt bij de auto van de zaak als zakelijk
    return r

def is_rit(r):
    return isinstance(r, list) and len(r) == 11 and r[SOORT] in ("z", "p") and isinstance(r[KM], (int, float))

def naam(soort): return "zakelijke rit" if soort == "z" else "privérit"

def Naam(soort):
    n = naam(soort)
    return n[0].upper() + n[1:]

def km_tekst(km):
    """'23 km', '2,5 km'."""
    return f"{round(km, 1):g}".replace(".", ",") + " km"

def km_punt(km):
    """'1.234' (hele km, punt als scheiding)."""
    return f"{round(km):,}".replace(",", ".")

# ---------------------------------------------------------------- kilometerstand

def stand_bij(staat, km):
    """Begin- en eindstand voor een nieuwe rit van km, en de geschatte stand schuift door. (None, None) als de
    gebruiker nog geen kilometerstand gaf (instelling kmstand)."""
    s = staat.get("stand")
    if not isinstance(s, dict) or not isinstance(s.get("km"), (int, float)): return None, None
    b = int(round(s["km"]))
    s["km"] = round(s["km"] + km, 1)
    return b, int(round(s["km"]))

def schuif_standen(ritten, na, delta, staat):
    """Een rit werd langer, korter of gewist: de standen van de ritten daarna (en de geschatte stand) schuiven mee."""
    if not delta: return
    for r in ritten:
        if r[BEGIN] > na:
            if r[BSTAND] is not None: r[BSTAND] = max(0, int(round(r[BSTAND] + delta)))
            if r[ESTAND] is not None: r[ESTAND] = max(0, int(round(r[ESTAND] + delta)))
    s = staat.get("stand")
    if isinstance(s, dict) and isinstance(s.get("km"), (int, float)): s["km"] = max(0.0, round(s["km"] + delta, 1))

def neem_stand_over(staat, waarde):
    """De gebruiker gaf de kilometerstand in de instellingen: vanaf nu is dat de stand (een sprong ten opzichte van
    de ritten komt als 'niet geregistreerd' in de rittenlijst). Geeft True als er iets veranderde."""
    if isinstance(waarde, bool) or not isinstance(waarde, (int, float)) or not 0 < waarde <= MAX_STAND: return False
    s = staat.setdefault("stand", {})
    if s.get("inst") == waarde: return False
    s["inst"] = waarde; s["km"] = float(waarde)
    return True

# ---------------------------------------------------------------- aanpassen

def zet_km(r, km, alle, staat):
    """Afstand van een bewaarde rit aanpassen; eindstand en de ritten daarna schuiven mee."""
    nieuw_km = round(max(0.0, min(MAX_RIT_KM, km)), 1)
    delta = nieuw_km - r[KM]
    r[KM] = nieuw_km
    if r[ESTAND] is not None: r[ESTAND] = max(0, int(round(r[ESTAND] + delta)))
    schuif_standen(alle, r[BEGIN], delta, staat)
    if r[HOE] == "a": r[HOE] = "t"                     # nagekeken door de gebruiker
    return r[KM]

def volgend_doel(huidig, doelen):
    """Eén tik op Doel: het volgende uit de lijst (Woon-werk en de vaste doelen uit de instellingen), daarna weer leeg."""
    rij = [""] + [d for d in [WOON_WERK] + list(doelen) if d]
    rij = list(dict.fromkeys(rij))
    return rij[(rij.index(huidig) + 1) % len(rij)] if huidig in rij else rij[1 % len(rij)]

# ---------------------------------------------------------------- tellen

def totalen(ritten, oud, periode):
    """[km zakelijk, km privé, ritten zakelijk, ritten privé] voor 'JJJJ' of 'JJJJ-MM' (ritten en oude totalen)."""
    t = [0.0, 0.0, 0, 0]
    for r in ritten:
        if tijd.maand_van(r[BEGIN]).startswith(periode):
            i = 0 if r[SOORT] == "z" else 1
            t[i] += r[KM]; t[i + 2] += 1
    for m, x in (oud or {}).items():
        if m.startswith(periode) and isinstance(x, list) and len(x) == 4:
            for i in range(4): t[i] += x[i]
    return [round(t[0], 1), round(t[1], 1), t[2], t[3]]

def tel_oud(oud, r):
    """Een rit valt uit de opslag (vol): zijn kilometers blijven in de totalen van zijn maand."""
    x = oud.setdefault(tijd.maand_van(r[BEGIN]), [0, 0, 0, 0])
    i = 0 if r[SOORT] == "z" else 1
    x[i] = round(x[i] + r[KM], 1); x[i + 2] += 1

# ---------------------------------------------------------------- belasting (bedragen van de Belastingdienst)

TARIEF_CENT = {2024: 23, 2025: 23, 2026: 25}        # onbelaste vergoeding en aftrek per zakelijke km (2026: 0,25)
GRENS_PRIVE = 500                                    # auto van de zaak: hooguit 500 km privé per kalenderjaar

def tarief(jaar):
    if jaar in TARIEF_CENT: return TARIEF_CENT[jaar]
    bekend = sorted(TARIEF_CENT)
    return TARIEF_CENT[bekend[-1] if jaar > bekend[-1] else bekend[0]]

def euro(cent):
    e, c = divmod(int(round(cent)), 100)
    return f"€ {e:,}".replace(",", ".") + f",{c:02d}"
