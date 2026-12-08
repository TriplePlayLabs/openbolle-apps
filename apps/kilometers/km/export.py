"""De rittenlijst van één jaar als CSV (POST /export, de telefoon deelt hem). Voor Excel en Numbers: puntkomma's,
decimale komma, UTF-8 met BOM. Kolommen zoals het model van de Belastingdienst voor een rittenregistratie:
datum, begin- en eindstand, vertrek- en aankomstadres, zakelijk of privé, en de route of het doel. Bovenaan de auto
(merk en type, kenteken) en de periode; een sprong in de kilometerstand tussen twee ritten staat erin als
'niet geregistreerd' (zulke kilometers ziet de Belastingdienst als privé). Onderaan de totalen.
"""
from . import ritten as R, tijd
from .instel import SITUATIES

KOLOMMEN = ["Datum", "Vertrek", "Aankomst", "Beginstand", "Eindstand", "Afstand (km)", "Zakelijk of privé",
            "Vertrekadres", "Aankomstadres", "Doel of route", "Vastgelegd"]
HOE = {"a": "vanzelf gemeten (geschat)", "t": "met tikken", "s": "met kilometerstand", "m": "uit eerdere versie"}

def cel(x):
    """Eén veld: tussen aanhalingstekens als het moet, en nooit een formule (=, +, -, @ vooraan)."""
    s = "" if x is None else str(x)
    if s[:1] in ("=", "+", "-", "@") and not s.lstrip("-").replace(",", "").isdigit(): s = "'" + s
    return '"' + s.replace('"', '""') + '"' if any(c in s for c in ';"\n\r') else s

def km(x): return f"{round(x, 1):.1f}".replace(".", ",")

def regel(*x): return ";".join(cel(v) for v in x)

def csv(data, ins, jaar):
    rs = sorted(data.lijst(jaar), key=lambda r: r[R.BEGIN])
    uit = [regel(f"Rittenregistratie {jaar}"), regel("Situatie", SITUATIES[ins.situatie]),
           regel("Kenteken", ins.kenteken), regel("Merk en type", ins.auto),
           regel("Periode", f"{tijd.datum(rs[0][R.BEGIN])} tot en met {tijd.datum(rs[-1][R.EIND])}" if rs else ""),
           "", regel(*KOLOMMEN)]
    vorige = None
    for r in rs:
        if vorige is not None and r[R.BSTAND] is not None and r[R.BSTAND] > vorige:
            uit.append(regel(tijd.datum(r[R.BEGIN]), "", "", vorige, r[R.BSTAND], km(r[R.BSTAND] - vorige),
                             "niet geregistreerd", "", "", "verschil in kilometerstand", ""))
        uit.append(regel(tijd.datum(r[R.BEGIN]), tijd.uur(r[R.BEGIN]), tijd.uur(r[R.EIND]), r[R.BSTAND], r[R.ESTAND],
                         km(r[R.KM]), R.SOORT_NAAM[r[R.SOORT]], ins.adres(r[R.VAN]), ins.adres(r[R.NAAR]), r[R.DOEL],
                         HOE.get(r[R.HOE], "")))
        if r[R.ESTAND] is not None: vorige = r[R.ESTAND]
    t = R.totalen(rs, data.oud(), f"{jaar:04d}")
    uit += ["", regel("Totaal zakelijk (km)", km(t[0])), regel("Totaal privé (km)", km(t[1]))]
    if ins.zaak:
        uit.append(regel("Grens auto van de zaak", f"{R.GRENS_PRIVE} km privé per kalenderjaar (minder bij een deel van het jaar)"))
    else:
        wat = "Onbelaste vergoeding" if ins.situatie == "eigen" else "Aftrek"
        uit.append(regel(f"{wat} ({R.euro(R.tarief(jaar))} per zakelijke km)", R.euro(t[0] * R.tarief(jaar))))
    if any(m.startswith(f"{jaar:04d}") for m in data.oud()):
        uit.append(regel("Let op", "de totalen bevatten ritten die niet meer per rit in deze lijst staan"))
    uit.append(regel("Let op", "afstanden die vanzelf gemeten zijn, zijn een schatting; kijk ze na met de kilometerstand"))
    return "﻿" + "\r\n".join(uit) + "\r\n"

def export(data, ins, jaar):
    return {"bestand": f"kilometers-{jaar}.csv", "csv": csv(data, ins, jaar)}
