// Plekken op de kaart (recht kaart:punten): wat de broker aan een app vraagt en wat hij van het antwoord overhoudt.
// Dezelfde regels als tools/punten.py. De broker vraagt per vak van 0,05 graden (ongeveer 5 km); een app ziet nooit
// waar iemand is. Kleur, icoon, geluid en het moment van waarschuwen bepaalt openBolle.
export const SOORTEN = ["controle", "gevaar", "afsluiting", "parkeren", "plek"];
export const WAARSCHUWT = ["controle", "gevaar", "afsluiting"];   // alleen hiervoor kan Bolle waarschuwen (met kaart:waarschuwen)
export const VAK_GRADEN = 0.05, MARGE = 0.002;
export const GRENS = { perVak: 50, geldig: 86400, titel: 20, tekst: 70 };
const ID = /^[A-Za-z0-9_.-]{1,24}$/;
const VELDEN = new Set(["id", "lat", "lon", "soort", "titel", "tekst", "richting", "geldig_s"]);

/** De body van POST /punten voor een plek: het vak, en het gebied eromheen (het vak plus één vak rondom). */
export function puntenVerzoek(lat, lon) {
  const la = Math.floor(lat / VAK_GRADEN + 1e-9), lo = Math.floor(lon / VAK_GRADEN + 1e-9);
  const r = (x) => Math.round(x * VAK_GRADEN * 100) / 100;
  return { vak: { lat: r(la), lon: r(lo), graden: VAK_GRADEN }, gebied: { zuid: r(la - 1), west: r(lo - 1), noord: r(la + 2), oost: r(lo + 2) } };
}

/** De regels van het manifest in gewone taal (het schema dwingt ze ook af). */
export function puntenManifestFouten(m) {
  const r = new Set(m.rechten ?? []), soorten = m.punten?.soorten ?? [], f = [];
  if (r.has("kaart:waarschuwen") && !r.has("kaart:punten")) f.push("recht kaart:waarschuwen kan niet zonder kaart:punten");
  if (m.punten && !r.has("kaart:punten")) f.push("punten zonder recht kaart:punten");
  if (r.has("kaart:punten") && !m.punten) f.push("recht kaart:punten zonder blok punten");
  if (r.has("kaart:waarschuwen") && !soorten.some((s) => WAARSCHUWT.includes(s))) f.push(`recht kaart:waarschuwen zonder soort die kan waarschuwen (${WAARSCHUWT.join(", ")})`);
  return f;
}

const getal = (x) => typeof x === "number" && Number.isFinite(x);

/** { goed, weg, letOp }: de punten die doorkomen, waarom de rest wegvalt, en wat anders wordt dan je misschien denkt. */
export function puntenZeef(m, antwoord, vraag) {
  if (!antwoord || typeof antwoord !== "object" || !Array.isArray(antwoord.punten)) return { goed: [], weg: ['het antwoord moet {"punten": [...]} zijn'], letOp: [] };
  const soorten = new Set(m.punten?.soorten ?? []), g = vraag.gebied, goed = [], weg = [], letOp = [], gezien = new Set();
  antwoord.punten.forEach((p, n) => {
    let waar = `punt ${n + 1}`;
    if (!p || typeof p !== "object" || Array.isArray(p)) return weg.push(`${waar}: geen object`);
    if (typeof p.id === "string") waar += ` (${p.id.slice(0, 24)})`;
    if (typeof p.id !== "string" || !ID.test(p.id)) return weg.push(`${waar}: id moet 1 tot 24 tekens zijn uit A-Z a-z 0-9 _ . -`);
    if (gezien.has(p.id)) return weg.push(`${waar}: id staat dubbel`);
    if (!SOORTEN.includes(p.soort)) return weg.push(`${waar}: soort moet een van deze zijn: ${SOORTEN.join(", ")}`);
    if (!soorten.has(p.soort)) return weg.push(`${waar}: soort ${p.soort} staat niet in punten.soorten van app.yaml`);
    if (!getal(p.lat) || !getal(p.lon)) return weg.push(`${waar}: lat en lon moeten getallen zijn (graden)`);
    if (p.lat < g.zuid - MARGE || p.lat > g.noord + MARGE || p.lon < g.west - MARGE || p.lon > g.oost + MARGE) return weg.push(`${waar}: ligt buiten het gevraagde gebied`);
    if (!getal(p.geldig_s) || p.geldig_s < 1) return weg.push(`${waar}: geldig_s (seconden, hooguit ${GRENS.geldig}) is verplicht`);
    if (goed.length >= GRENS.perVak) return weg.push(`${waar}: meer dan ${GRENS.perVak} punten per vak`);
    gezien.add(p.id); goed.push(p);
    if (p.geldig_s > GRENS.geldig) letOp.push(`${p.id}: geldig_s wordt ${GRENS.geldig} (hooguit een etmaal)`);
    if (typeof p.titel === "string" && [...p.titel].length > GRENS.titel) letOp.push(`${p.id}: titel wordt afgekapt op ${GRENS.titel} tekens`);
    if (typeof p.tekst === "string" && [...p.tekst].length > GRENS.tekst) letOp.push(`${p.id}: tekst wordt afgekapt op ${GRENS.tekst} tekens`);
    const extra = Object.keys(p).filter((k) => !VELDEN.has(k)).sort();
    if (extra.length) letOp.push(`${p.id}: ${extra.join(", ")} wordt genegeerd (kleur, icoon en geluid bepaalt openBolle)`);
  });
  return { goed, weg, letOp };
}
