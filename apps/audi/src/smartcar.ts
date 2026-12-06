/**
 * Audi via Smartcar, een gelicentieerde aggregator (https://smartcar.com). Smartcar haalt de gegevens bij de
 * Volkswagen Group (VW Group Info Services, de officiële B2B-weg voor Audi in Europa); openBolle ziet geen wachtwoord.
 *
 * STAAT UIT tot openBolle een contract met Smartcar heeft: zonder SMARTCAR_CLIENT_ID en SMARTCAR_CLIENT_SECRET in de
 * geheimen van het platform toont de broker deze app niet in de winkel. Vóór het aanzetten bij Smartcar navragen:
 * gaan nieuwe Audi-koppelingen in Nederland via VW Group Info Services (en niet via de inlog van de Audi-app)?
 *
 * Alleen het omzetten staat hier; OAuth doet de broker (app.yaml), de rest de kern (auto.ts).
 * API: https://smartcar.com/docs/api-reference (v2.0): GET /vehicles, POST /vehicles/{id}/batch met /battery
 * (percentRemaining 0..1, range km), /charge (isPluggedIn, state), /charge/limit (limit 0..1), /odometer (distance km).
 * Met sc-unit-system: metric. De auto wordt er niet wakker van: Smartcar geeft wat de auto het laatst meldde.
 */
import { BronFout, type AutoStand, type Bewaard, type Bron, type Vraag } from "./auto.js";

const API = process.env.SMARTCAR_API ?? "https://api.smartcar.com/v2.0";      // SMARTCAR_API alleen om te testen
const PADEN = ["/battery", "/charge", "/charge/limit", "/odometer"];
const obj = (x: unknown): Record<string, unknown> => (x && typeof x === "object" ? (x as Record<string, unknown>) : {});
const num = (x: unknown): number | undefined => (typeof x === "number" && Number.isFinite(x) ? x : undefined);

/** Antwoord van /batch -> AutoStand (puur, getest). Een deel dat mislukt (bv. geen laadlimiet bij dit model) telt niet. */
export function naarStand(batch: unknown, id: string, model: string | undefined, nu = Date.now()): AutoStand {
  const delen = new Map<string, { body: Record<string, unknown>; tijd?: number }>();
  for (const r of (obj(batch).responses as unknown[] | undefined) ?? []) {
    const x = obj(r);
    if (x.code !== 200 || typeof x.path !== "string") continue;
    const leeftijd = Date.parse(String(obj(x.headers)["sc-data-age"] ?? ""));
    delen.set(x.path, { body: obj(x.body), ...(Number.isFinite(leeftijd) ? { tijd: leeftijd } : {}) });
  }
  const accu = delen.get("/battery"), laden = delen.get("/charge");
  const pct = num(accu?.body.percentRemaining), limiet = num(delen.get("/charge/limit")?.body.limit);
  const s: AutoStand = { tijd: Math.min(nu, accu?.tijd ?? nu), voertuigId: id };
  if (pct !== undefined) s.accu = Math.round(pct * 1000) / 10;
  const bereik = num(accu?.body.range); if (bereik !== undefined) s.bereikKm = Math.round(bereik);
  if (laden) {
    s.laadt = laden.body.state === "CHARGING";
    if (typeof laden.body.isPluggedIn === "boolean") s.aanDeLader = laden.body.isPluggedIn;
  }
  if (limiet !== undefined) s.limiet = Math.round(limiet * 100);
  const km = num(delen.get("/odometer")?.body.distance); if (km !== undefined) s.km = Math.round(km);
  if (model) s.model = model;
  return s;
}

export const bron: Bron = {
  merk: "Audi",
  kleur: "#BB0A30",
  maandMax: 1500,               // af te stemmen op het contract met Smartcar (prijs per auto per maand, aanvragen per auto)
  aanvragenPerKeer: PADEN.length,
  async haal(token: string, vraag: Vraag, vorige: Bewaard | null): Promise<AutoStand> {
    const h = { Authorization: "Bearer " + token, "sc-unit-system": "metric" };
    let id = vorige?.voertuigId, model = vorige?.model;
    if (!id) {                                                   // alleen de eerste keer: welke auto en welk model
      id = (obj(await vraag(`${API}/vehicles`, { headers: h })).vehicles as string[] | undefined)?.[0];
      if (typeof id !== "string") throw new BronFout(404);
      const a = obj(await vraag(`${API}/vehicles/${encodeURIComponent(id)}`, { headers: h }));
      model = ["Audi", a.model].filter((x) => typeof x === "string" && x).join(" ").slice(0, 40) || undefined;
    }
    const batch = await vraag(`${API}/vehicles/${encodeURIComponent(id)}/batch`, {
      methode: "POST", headers: h, body: { requests: PADEN.map((path) => ({ path })) } });
    return naarStand(batch, id, model);
  },
  foutTekst(status) {
    if (status === 409) return "Audi vraagt eerst iets in de Audi-app";     // bv. Audi connect verlopen of geen hoofdgebruiker
    return undefined;
  },
};
