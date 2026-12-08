"""Verhuizen naar de openBolle-app (versie 3): de ritten van één jaar in een vaste vorm, zodat de app ze één keer
overneemt. Daarna verwijdert de app deze app, en de broker wist de opslag. Puur: geen I/O.

Vorm (CSV, puntkomma, UTF-8, geen BOM), regel 1 `kilometers-verhuis;1;<jaar>`, regel 2 de kolommen, dan één regel per rit:
  id;begin;eind;soort;km;bstand;estand;van;naar;doel;hoe
    begin, eind   epoch-seconden          soort  z | p          km  met een punt (23.4)
    bstand, estand  hele km of leeg       van, naar  thuis | werk | "52.09,5.12" (ca. 1 km) | leeg
    hoe           a | t | s | m (zie ritten.py)
Geen formules: een veld dat met = + - @ begint krijgt een ' ervoor (alleen doel kan dat zijn)."""
from . import ritten as R

KOLOMMEN = ["id", "begin", "eind", "soort", "km", "bstand", "estand", "van", "naar", "doel", "hoe"]


def cel(x):
    s = "" if x is None else str(x)
    if s[:1] in ("=", "+", "-", "@"): s = "'" + s
    return '"' + s.replace('"', '""') + '"' if any(c in s for c in ';"\n\r') else s


def jaren(data):
    """De jaren waarin ritten staan (ook oudere die nog niet opgeruimd zijn), nieuwste eerst, hooguit 3."""
    js = sorted(set(data.staat.get("jaren", [])) | {j for j, l in data.jaren.items() if l}, reverse=True)
    return [j for j in js if data.lijst(j)][:3]


def csv(data, jaar):
    rs = sorted(data.lijst(jaar), key=lambda r: r[R.BEGIN])
    uit = [f"kilometers-verhuis;1;{int(jaar)}", ";".join(KOLOMMEN)]
    for r in rs:
        uit.append(";".join(cel(v) for v in (r[R.ID], r[R.BEGIN], r[R.EIND], r[R.SOORT], round(float(r[R.KM]), 1),
                                             r[R.BSTAND], r[R.ESTAND], r[R.VAN], r[R.NAAR], r[R.DOEL], r[R.HOE])))
    return "\r\n".join(uit) + "\r\n"


def export(data, jaar):
    return {"bestand": f"kilometers-verhuis-{int(jaar)}.csv", "csv": csv(data, jaar)}
