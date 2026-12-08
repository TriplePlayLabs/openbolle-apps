"""Vanzelf bijhouden (instelling 'automatisch'): elke keer dat openBolle of de telefoon het scherm of de lijst met apps
ophaalt, krijgt de app of de auto rijdt (recht rit:status) en de afgeronde plek. Daaruit:
  - rijdt hij en loopt er geen rit: een rit begint (zakelijk of privé volgens de instelling 'standaard');
  - rijdt hij: het stuk sinds de vorige plek telt op (meten.py), en 'laatst rijdend' schuift op;
  - staat hij STOP_S stil (of was er lang niets, en staat hij nu weer bij dezelfde plek): de rit is klaar, met als
    eindtijd de laatste keer rijdend. Een vanzelf gemeten rit van bijna niets vervalt (loopt.MIN_AUTO_KM).
Zonder rit:status (rijdt onbekend) gebeurt hier niets. openBolle ververst de lijst ongeveer elke 2 minuten, dus
korter stilstaan dan STOP_S (een stoplicht, tanken) breekt een rit niet af. Staat de auto stil zonder rit, dan
onthoudt de app die plek (staat["rust"], afgerond) als vertrekpunt van de volgende rit; bij vertrek gaat hij weg.
"""
from . import loopt, meten

STOP_S = 300                 # zo lang stil = de rit is klaar
DOOR_KM = 2.0                # na een gat (geen verbinding): verder weg dan dit = dezelfde rit reed door

def volg(data, ctx, aan, standaard, nu):
    """Geeft True als de staat of de ritten veranderden (dan bewaren)."""
    rijdt = ctx.get("rijdt")
    if not isinstance(rijdt, bool): return False
    nu = int(nu)
    p = meten.plek(ctx)
    l = data.staat.get("loopt")
    veranderd = False
    if isinstance(l, dict) and l.get("lb") and aan and nu - l["lb"] >= STOP_S:
        vorige = l.get("p")
        verder = p is not None and isinstance(vorige, list) and len(vorige) == 3 and meten.hemelsbreed(vorige[:2], p) > DOOR_KM
        if not (rijdt and verder):                  # rijdend en ver weg: geen verbinding gehad, de rit reed door
            if not rijdt: meten.meet(l, p, nu, altijd=True)      # waar hij nu staat, is de aankomst
            loopt.sluit(data, l["lb"])
            l, veranderd = None, True
    if rijdt:
        for k in ("kies", "zicht", "vraag"):           # rijdend geen nakijken, plekken of vraag meer open
            if data.staat.pop(k, None) is not None: data.markeer()
        if not isinstance(l, dict):
            if not aan: return veranderd
            l = loopt.begin(data, standaard, nu, p, hoe="a")
        else:
            meten.meet(l, p, nu)
        l["lb"], l["stil"] = nu, None
        data.markeer()
        return True
    if isinstance(l, dict) and l.get("lb") and not l.get("stil"):
        meten.meet(l, p, nu, altijd=True)
        l["stil"] = nu
        data.markeer(); veranderd = True
    elif not isinstance(l, dict) and aan and p is not None:
        rust = data.staat.get("rust")                # waar de auto stilstaat: het vertrekpunt van de volgende rit
        if not (isinstance(rust, list) and rust[:2] == list(p)):
            data.staat["rust"] = [p[0], p[1], nu]; data.markeer(); veranderd = True
    return veranderd
