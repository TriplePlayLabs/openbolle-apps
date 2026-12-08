"""Een tik op het scherm (recht vragen:stellen; tijdens het rijden laat de broker hem niet door). Eén tik = één ding.
Geeft de korte tekst terug (hooguit 40 tekens) die openBolle en de telefoon even laten zien.

  start-z, start-p          zelf een zakelijke of privérit beginnen (hier en nu)
  klaar                     de lopende rit bewaren; daarna staat hij klaar om na te kijken
  soort-<id> | soort-loopt  schakelaar zakelijk: antwoord aan = zakelijk, uit = privé
  doel-<id> | doel-loopt    het volgende doel (Woon-werk en de vaste doelen uit de instellingen)
  plus1-, min1-, plus10-, min10-<id>   de afstand van een bewaarde rit bijstellen
  ritten, vorige-<id>       de laatste rit nakijken, of de rit daarvoor
  wisvraag-<id|loopt>, wis  wissen: eerst de vraag, dan ja of nee
  plekken, plek-thuis, plek-werk, plek-wis, terug     thuis en werk vastleggen (de afgeronde plek van nu)
"""
import time
from . import loopt, meten, ritten as R, tijd

STAPPEN = {"plus1": 1, "min1": -1, "plus10": 10, "min10": -10}

def _rit(data, x):
    try: return data.vind(int(x))[1]
    except (TypeError, ValueError): return None

def _kies(data, r, nu):
    data.staat["kies"] = {"id": r[R.ID], "t": nu}; data.markeer()

def doe(data, ins, ctx, actie, antwoord):
    nu = int(time.time())
    st = data.staat
    l = st.get("loopt")
    w, _, x = actie.partition("-")
    if actie in ("start-z", "start-p"):
        if l: return "Er loopt al een rit"
        st.pop("kies", None); st.pop("zicht", None)
        l = loopt.begin(data, actie[-1], nu, meten.plek(ctx), hoe="t")
        return f"{R.Naam(l['s'])} begonnen"
    if actie == "klaar":
        if not l: return "Er loopt geen rit"
        meten.meet(l, meten.plek(ctx), nu, altijd=True)
        r = loopt.sluit(data, nu)
        if r is None: return "Er loopt geen rit"
        _kies(data, r, nu)
        return f"Bewaard: {R.km_tekst(r[R.KM])} {R.SOORT_NAAM[r[R.SOORT]]}"
    if w == "soort":                                 # aan = zakelijk, uit = privé; een gewone tik wisselt
        doel = l if x == "loopt" else _rit(data, x)
        if not doel: return "Er loopt geen rit" if x == "loopt" else "Die rit is er niet meer"
        nu_s = doel["s"] if x == "loopt" else doel[R.SOORT]
        s = {"aan": "z", "uit": "p"}.get(antwoord, "p" if nu_s == "z" else "z")
        if x == "loopt":
            doel["s"] = s; data.markeer()
            return f"Nu een {R.naam(s)}"
        doel[R.SOORT] = s; data.markeer(data.vind(doel[R.ID])[0])
        return f"{R.Naam(s)}: {R.km_tekst(doel[R.KM])}"
    if w == "doel":
        if x == "loopt":
            if not l: return "Er loopt geen rit"
            l["d"] = R.volgend_doel(l.get("d") or "", ins.doelen); data.markeer()
            return f"Doel: {l['d'] or 'geen'}"
        r = _rit(data, x)
        if r is None: return "Die rit is er niet meer"
        r[R.DOEL] = R.volgend_doel(r[R.DOEL], ins.doelen); data.markeer(data.vind(r[R.ID])[0]); _kies(data, r, nu)
        return f"Doel: {r[R.DOEL] or 'geen'}"
    if w in STAPPEN:
        r = _rit(data, x)
        if r is None: return "Die rit is er niet meer"
        R.zet_km(r, r[R.KM] + STAPPEN[w], data.alle(), st)
        for j in list(data.jaren): data.markeer(j)
        _kies(data, r, nu)
        return R.km_tekst(r[R.KM])
    if actie == "ritten":
        alle = data.alle()
        if not alle: return "Nog geen ritten"
        st.pop("zicht", None); _kies(data, alle[-1], nu)
        return "Laatste rit"
    if w == "vorige":
        alle = data.alle()
        r = _rit(data, x)
        i = alle.index(r) if r in alle else len(alle)
        if i == 0: return "Dit is de oudste rit"
        _kies(data, alle[i - 1], nu)
        return rit_dag(alle[i - 1])
    if w == "wisvraag":
        if x == "loopt" and not l: return "Er loopt geen rit"
        if x != "loopt" and _rit(data, x) is None: return "Die rit is er niet meer"
        st["vraag"] = {"a": "wis", "id": "loopt" if x == "loopt" else int(x), "t": nu}; data.markeer()
        return "Wissen?"
    if actie == "wis":
        v = st.pop("vraag", None); data.markeer()
        if not (isinstance(v, dict) and nu - float(v.get("t") or 0) < 120): return "Tik nog eens op Wis rit"
        if antwoord != "ja": return "Niets gewist"
        if v.get("id") == "loopt":
            if not st.pop("loopt", None): return "Er loopt geen rit"
            return "De rit is gewist"
        r = data.wis(v.get("id"))
        if r is None: return "Die rit is er niet meer"
        R.schuif_standen(data.alle(), r[R.BEGIN], -r[R.KM], st)
        for j in list(data.jaren): data.markeer(j)
        st.pop("kies", None)
        return "De rit is gewist"
    if actie == "plekken":
        st.pop("kies", None); st["zicht"] = {"a": "plek", "t": nu}; data.markeer()
        return "Thuis en werk"
    if w == "plek":
        p = meten.plek(ctx)
        pl = st.setdefault("plekken", {})
        st["zicht"] = {"a": "plek", "t": nu}; data.markeer()
        if x == "wis":
            pl.clear(); return "Thuis en werk vergeten"
        if x in ("thuis", "werk"):
            if p is None: return "Geen plek bekend, probeer het zo"
            pl[x] = [p[0], p[1]]
            return f"{x.capitalize()} bewaard"
    if actie == "terug":
        st.pop("kies", None); st.pop("zicht", None); data.markeer()
        return "Klaar"
    return "Dat ken ik niet"

def rit_dag(r):
    return f"Rit van {tijd.dag(r[R.BEGIN])} {tijd.uur(r[R.BEGIN])}"
