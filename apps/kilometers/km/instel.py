"""De instellingen van de gebruiker (app.yaml, instellingen), uit context.instellingen, met veilige standaarden."""
import re

SITUATIES = {"zaak": "Auto van de zaak", "eigen": "Eigen auto, vergoeding van de werkgever",
             "ondernemer": "Eigen auto, zakelijk als ondernemer"}

def _tekst(x, n):
    return re.sub(r"[\x00-\x1f]", " ", str(x or "")).strip()[:n]

class Instellingen:
    def __init__(self, ctx):
        i = ctx.get("instellingen") if isinstance(ctx.get("instellingen"), dict) else {}
        self.situatie = i.get("situatie") if i.get("situatie") in SITUATIES else "zaak"
        self.standaard = "p" if str(i.get("standaard") or "").startswith("priv") else "z"
        self.automatisch = i.get("automatisch") is not False
        k = i.get("kmstand")
        self.kmstand = k if isinstance(k, (int, float)) and not isinstance(k, bool) and k > 0 else None
        self.kenteken = _tekst(i.get("kenteken"), 12).upper()
        self.auto = _tekst(i.get("auto"), 40)
        self.thuis = _tekst(i.get("thuis"), 80)
        self.werk = _tekst(i.get("werk"), 80)
        self.doelen = [d for d in (_tekst(x, 40) for x in str(i.get("doelen") or "").split(",")) if d][:8]

    @property
    def zaak(self): return self.situatie == "zaak"

    def adres(self, label):
        """Het adres bij een label van een rit: thuis en werk uit de instellingen, anders de afgeronde plek."""
        if label == "thuis": return self.thuis or "Thuis"
        if label == "werk": return self.werk or "Werk"
        if label and "," in label: return f"omgeving {label.replace(',', ', ')} (ca. 1 km)"
        return ""
