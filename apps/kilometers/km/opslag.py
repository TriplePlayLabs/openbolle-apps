"""De ritten in de opslag van de broker (recht opslag:klein), per installatie, dus alleen van deze gebruiker.

Sleutels:
  staat          {"v": 2, "loopt": {...}, "volgnr": n, "stand": {...}, "plekken": {...}, "kies": {...}, "zicht": {...},
                  "vraag": {...}, "oud": {"JJJJ-MM": [km z, km p, ritten z, ritten p]}, "jaren": [2025, 2026]}
  ritten-JJJJ    de ritten van dat jaar (ritten.py), oudste eerst
  ritten         versie 1 (tot 1.2.1): wordt één keer omgezet en dan gewist; niets gaat verloren
Bewaard: dit jaar en vorig jaar (een heel jaar om de rittenlijst te exporteren). Past het niet meer in
runtime.opslag_kb, dan vallen de oudste ritten weg, maar hun kilometers blijven in de totalen (oud).
  broker  GET/PUT/DELETE /plugin/v1/opslag/<sleutel>   (met het aanroep_token uit de context)
"""
import json, os, time, urllib.error, urllib.request
from datetime import date
from . import ritten as R, tijd

BROKER = os.environ.get("BROKER_URL", "http://plugins:8000")
MAX_BYTES = 248 * 1024                    # runtime.opslag_kb is 256: alle sleutels samen

class BrokerFout(Exception): pass

def _broker(ctx, sleutel, methode, body=None):
    r = urllib.request.Request(f"{BROKER}/plugin/v1/opslag/{sleutel}", data=body, method=methode,
                               headers={"Authorization": "Bearer " + str(ctx.get("aanroep_token") or ""),
                                        **({"Content-Type": "application/octet-stream"} if body is not None else {})})
    try:
        with urllib.request.urlopen(r, timeout=2) as x: return x.read()
    except urllib.error.HTTPError as e:
        if e.code == 404 and methode in ("GET", "DELETE"): return None
        raise BrokerFout(e.code)
    except OSError as e:
        raise BrokerFout(type(e).__name__)

def _json(b, leeg):
    try: d = json.loads(b) if b else leeg
    except ValueError: d = leeg
    return d if isinstance(d, type(leeg)) else leeg

def _dump(x): return json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode()

class Data:
    """Staat en ritten van één installatie, voor één aanroep. Wat verandert, wordt bij bewaar() geschreven."""
    def __init__(self, ctx):
        self.ctx, self.jaren, self.vuil, self.weg = ctx, {}, set(), set()
        self.staat = _json(_broker(ctx, "staat", "GET"), {})
        if self.staat.get("v") != 2:
            self.staat = {"v": 2, "volgnr": 1, "jaren": [], "oud": {}}
            self._zet_om(_json(_broker(ctx, "ritten", "GET"), {}))
        nu = tijd.jaar_van(None)
        for j in (nu - 1, nu): self.lijst(j)

    def lijst(self, jaar):
        if jaar not in self.jaren:
            self.jaren[jaar] = [r for r in _json(_broker(self.ctx, f"ritten-{jaar}", "GET"), []) if R.is_rit(r)] \
                if jaar in self.staat.get("jaren", []) else []
        return self.jaren[jaar]

    def alle(self):
        """Alle geladen ritten, oudste eerst (dit en vorig jaar)."""
        return sorted((r for l in self.jaren.values() for r in l), key=lambda r: r[R.BEGIN])

    def vind(self, rid):
        for j, l in self.jaren.items():
            for r in l:
                if r[R.ID] == rid: return j, r
        return None, None

    def nieuw_id(self):
        n = int(self.staat.get("volgnr") or 1)
        self.staat["volgnr"] = n + 1; self.markeer()
        return n

    def voeg_toe(self, r):
        j = tijd.jaar_van(r[R.BEGIN])
        l = self.lijst(j)
        l.append(r); l.sort(key=lambda x: x[R.BEGIN])
        self.markeer(j)
        return r

    def wis(self, rid):
        j, r = self.vind(rid)
        if r is None: return None
        self.jaren[j].remove(r); self.markeer(j)
        return r

    def markeer(self, jaar=None):
        self.vuil.add("staat" if jaar is None else jaar)
        if jaar is not None: self.vuil.add("staat")

    def oud(self): return self.staat.setdefault("oud", {})

    # ------------------------------------------------------------ versie 1 omzetten (nooit iets weggooien)
    def _zet_om(self, v1):
        if not v1: return
        per_maand = {}
        for x in v1.get("ritten") or []:
            try:
                d = date.fromisoformat(x[0]); s = "z" if x[1] == "z" else "p"; km = float(x[4])
            except (TypeError, ValueError, IndexError): continue
            t = tijd.epoch_van_datum(d)
            self.voeg_toe(R.nieuw(self.nieuw_id(), t, t, s, km, doel=str(x[5] or "")[:40], hoe="m",
                                  bstand=x[2] if isinstance(x[2], int) else None, estand=x[3] if isinstance(x[3], int) else None))
            p = per_maand.setdefault(tijd.maand_van(t), [0, 0, 0, 0]); i = 0 if s == "z" else 1
            p[i] += km; p[i + 2] += 1
        for m, t in (v1.get("maanden") or {}).items():          # ritten die al uit de 100 waren gevallen
            if isinstance(t, list) and len(t) == 4:
                p = per_maand.get(m, [0, 0, 0, 0])
                rest = [round(max(0, t[i] - p[i]), 1) for i in range(2)] + [max(0, t[i] - p[i]) for i in (2, 3)]
                if any(rest): self.oud()[m] = rest
        l = v1.get("loopt")
        if isinstance(l, dict) and l.get("s") in ("z", "p"):
            if l.get("k"):                                       # op Klaar getikt, nog niet bewaard: nu bewaren
                if int(l.get("km") or 0) > 0:
                    self.voeg_toe(R.nieuw(self.nieuw_id(), l.get("t") or time.time(), l["k"], l["s"], l["km"],
                                          doel=l.get("d") or "", bstand=l.get("b")))
            else:
                self.staat["loopt"] = {"t": int(l.get("t") or time.time()), "s": l["s"], "b": l.get("b"),
                                       "d": l.get("d") or "", "g": float(l.get("g") or 0), "hoe": "t"}
        self.markeer(); self.weg.add("ritten")

# ---------------------------------------------------------------- lezen en schrijven

def lees(ctx): return Data(ctx)

def bewaar(data):
    """Schrijft wat veranderde. Oudere jaren dan vorig jaar gaan weg; te vol: de oudste ritten weg (totalen blijven)."""
    if not data.vuil and not data.weg: return
    nu = tijd.jaar_van(None)
    st = data.staat
    bekend = set(st.get("jaren", [])) | {j for j, l in data.jaren.items() if l}
    for j in sorted(bekend):
        if j < nu - 1:
            data.weg.add(f"ritten-{j}"); data.jaren.pop(j, None); bekend.discard(j)
    st["jaren"] = sorted(j for j in bekend if data.jaren.get(j) or j not in data.jaren)
    while True:
        delen = {j: _dump(data.jaren[j]) for j in data.jaren}
        if sum(map(len, delen.values())) + len(_dump(st)) <= MAX_BYTES: break
        oudste = min((j for j in data.jaren if data.jaren[j]), default=None)
        if oudste is None: break
        R.tel_oud(data.oud(), data.jaren[oudste].pop(0)); data.markeer(oudste)
    for j in sorted(k for k in data.vuil if k != "staat"):
        if j in data.jaren:
            if data.jaren[j]: _broker(data.ctx, f"ritten-{j}", "PUT", delen[j])
            else: _broker(data.ctx, f"ritten-{j}", "DELETE")
    _broker(data.ctx, "staat", "PUT", _dump(st))
    for k in sorted(data.weg): _broker(data.ctx, k, "DELETE")
    data.vuil.clear(); data.weg.clear()
