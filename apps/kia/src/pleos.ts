/**
 * Kia via de Pleos Vehicle Data API: de officiële weg van Hyundai Motor Group in Europa (ook de weg die Kia noemt
 * voor de EU Data Act). De eigenaar logt in op de pagina van Kia en kiest daarna zelf welke auto hij deelt; openBolle
 * ziet geen wachtwoord. Docs: https://document.pleos.ai/en/api-reference/vehicle-data-api/intro
 *
 * STAAT UIT tot openBolle bij Pleos is goedgekeurd: zonder PLEOS_CLIENT_ID en PLEOS_CLIENT_SECRET op het platform
 * toont de broker deze app niet in de winkel. Daarvoor nodig: een project in Pleos Playground, toegang tot de
 * Vehicle Data API aanvragen met de doorlink https://openbolle.nl/v1/oauth/pleos/terug, en de voorwaarden en prijs.
 *
 * Hyundai en Genesis werken precies zo: kopieer deze app en zet MERK en de Brand-waarden in app.yaml op hyundai of
 * genesis.
 *
 * Bevestigd uit de docs (6-12-2026): GET /v1/vehicles/consent (data.vehicles[].vin, sellname, name) en
 * GET /v1/vehicles/{vin}/batteries (data.stateOfCharge in %, data.charging). Header Brand verplicht.
 * Nog te bevestigen (veldnamen niet leesbaar in de docs): tijd tot vol, aan de lader, het tijdstip van de meting, en
 * de kilometerstand (GET /v1/vehicles/{vin}/driving). Die worden pas gebruikt als ze er met een bekende naam staan.
 * Bereik, laadlimiet en laadvermogen noemen de docs niet. Het minimum (accu en leeftijd) is genoeg voor de route.
 */
import { BronFout, type AutoStand, type Bewaard, type Bron, type Vraag } from "./auto.js";

export const MERK = "kia";
const API = process.env.PLEOS_API ?? "https://api.pleos.ai/v1";            // PLEOS_API alleen om te testen
const obj = (x: unknown): Record<string, unknown> => (x && typeof x === "object" ? (x as Record<string, unknown>) : {});
const num = (x: unknown): number | undefined => (typeof x === "number" && Number.isFinite(x) ? x : undefined);
const data = (j: unknown) => obj(obj(j).data);

/** Eerste gedeelde auto uit GET /v1/vehicles/consent, of undefined. */
export function kiesAuto(j: unknown): { vin: string; model?: string } | undefined {
  const v = obj(((data(j).vehicles as unknown[] | undefined) ?? [])[0]);
  if (typeof v.vin !== "string" || !v.vin) return undefined;
  const naam = [v.sellname, v.name].find((x) => typeof x === "string" && x) as string | undefined;
  return { vin: v.vin, ...(naam ? { model: `Kia ${naam}`.slice(0, 40) } : {}) };
}

/** GET /v1/vehicles/{vin}/batteries -> AutoStand (puur, getest). */
export function naarStand(j: unknown, vin: string, model: string | undefined, nu = Date.now()): AutoStand {
  const d = data(j);
  const gemeld = [d.timestamp, d.updatedAt, d.lastUpdated].map((x) => (typeof x === "string" ? Date.parse(x) : NaN)).find(Number.isFinite);
  const s: AutoStand = { tijd: gemeld !== undefined ? Math.min(nu, gemeld) : nu, voertuigId: vin };
  const pct = num(d.stateOfCharge);
  if (pct !== undefined && pct >= 0 && pct <= 100) s.accu = pct;
  if (typeof d.charging === "boolean") s.laadt = d.charging;
  if (model) s.model = model;
  return s;
}

export const bron: Bron = {
  merk: "Kia",
  kleur: "#05141F",
  maandMax: 1500,               // af te stemmen op de prijs en limieten van Pleos (nog niet openbaar)
  async haal(token: string, vraag: Vraag, vorige: Bewaard | null): Promise<AutoStand> {
    const h = { Authorization: "Bearer " + token, Brand: MERK };
    let vin = vorige?.voertuigId, model = vorige?.model;
    if (!vin) {
      const a = kiesAuto(await vraag(`${API}/vehicles/consent`, { headers: h }));
      if (!a) throw new BronFout(404);                     // nog geen auto gedeeld (keuzescherm overgeslagen)
      vin = a.vin; model = a.model;
    }
    return naarStand(await vraag(`${API}/vehicles/${encodeURIComponent(vin)}/batteries`, { headers: h }), vin, model);
  },
  foutTekst(status) {
    if (status === 404) return "Geen Kia gedeeld: koppel opnieuw";
    return undefined;
  },
};
