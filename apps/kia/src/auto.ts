/**
 * Eén kern voor elke auto-app die via een officiële dienst gaat: de API van het merk, het Data Act-portaal of een
 * aggregator met contract. Nooit het wachtwoord van de gebruiker en nooit de inlog van de app van het merk nadoen.
 *
 * Wie doet wat:
 *   - de broker van openBolle doet de OAuth (oauth in app.yaml): toestemming op de telefoon, tokens versleuteld bij
 *     ons, verversen en intrekken. Deze app krijgt per aanroep alleen een kortlevend token.
 *   - deze kern doet de rest: de laatste stand bewaren, zuinig kijken (cache, maandbudget, Retry-After), het scherm
 *     op Bolle, de vraag van de assistent en POST /voertuig (recht voertuig:energie).
 *   - het merk levert alleen een Bron: met het token de stand ophalen en omzetten naar AutoStand.
 *
 * Gebruik (apps/<merk>/src/plugin.ts):
 *     import { maakAutoApp } from "./auto.js";
 *     import { bron } from "./merk.js";
 *     maakAutoApp(bron);
 *
 * Diensten als deze lezen de laatste stand die de auto zelf naar het merk stuurde: de auto wordt er niet wakker van.
 * Toch vragen we zo weinig mogelijk, want aggregators en merken rekenen per auto of per aanvraag.
 * Bron van dit bestand: sdk/typescript/src/auto.ts (kopie in elke auto-app, controleer-kopie.mjs kijkt het na).
 */
import { broker, BrokerFout, kaarten, knoppen, maakPlugin, schermen, waarde, type Actie, type Argumenten, type Blok,
  type Context, type Scherm, type Voertuig, type VoertuigWil } from "./openbolle.js";

/** Wat een auto weet, in één vorm voor elk merk. Alles behalve tijd is optioneel: vul alleen in wat de dienst geeft. */
export interface AutoStand {
  tijd: number;                // ms: wanneer de auto dit meldde (van de dienst zelf als die het zegt, anders nu)
  accu?: number;               // procent
  bereikKm?: number;
  laadt?: boolean;
  aanDeLader?: boolean;
  vermogenKw?: number;
  limiet?: number;             // laadlimiet in procent
  volOverMin?: number;         // minuten tot vol (tot de limiet)
  buiten?: number;             // graden
  km?: number;                 // kilometerstand
  voertuigId?: string;         // id bij de dienst of VIN; het platform bewaart alleen een hash
  model?: string;              // "Audi Q4 e-tron", tot 40 tekens
}

/** Wat de kern bewaart: de stand plus wanneer we keken en of de dienst ons liet wachten. */
export interface Bewaard extends Partial<AutoStand> {
  gekeken?: number;
  wachtTot?: number;
}

/** Een aanvraag bij de dienst, met tijdslimiet en telling. Geeft de JSON terug; gooit BronFout bij geen 2xx. */
export type Vraag = (url: string, init?: { methode?: string; headers?: Record<string, string>; body?: unknown }) => Promise<unknown>;

export interface Bron {
  merk: string;                // "Audi": titel van het scherm en in de zinnen
  kleur: `#${string}`;
  /** Hoeveel aanvragen per maand per auto hooguit (zie de prijs of het tegoed bij de dienst). */
  maandMax: number;
  /** Hoeveel aanvragen één keer kijken kost (voor de teller), standaard 1. */
  aanvragenPerKeer?: number;
  /** De stand ophalen met het token. Gooi BronFout(404) als er geen auto is. */
  haal(token: string, vraag: Vraag, vorige: Bewaard | null): Promise<AutoStand>;
  /** Zinnen voor als de dienst iets weigert (403: geen toestemming voor deze gegevens, enz.), optioneel. */
  foutTekst?(status: number): string | undefined;
}

export class BronFout extends Error {
  constructor(readonly status: number, readonly wachtMs = 0) { super(`dienst antwoordde ${status}`); }
}
class NietGekoppeld extends Error {}
class BudgetOp extends Error {}

const MIN = 60_000;
export const VERS = { laadtS: 10 * 60, rustS: 30 * 60 } as const;   // laden: om de 10 min, anders om het half uur
const TIJDSLIMIET_MS = 5000;

/** Hoe lang de stand meegaat (s); bijna door het maandbudget = rustiger aan. */
export function verversS(s: Bewaard | null, deel = 0): number {
  let t: number = s?.laadt ? VERS.laadtS : VERS.rustS;
  if (deel >= 0.9) t *= 4; else if (deel >= 0.7) t *= 2;
  return t;
}

export function magKijken(s: Bewaard | null, nu: number, o: { vers?: boolean; deel?: number } = {}): boolean {
  if (!s) return true;
  if (s.wachtTot && nu < s.wachtTot) return false;
  if (o.vers) return true;
  return nu - (s.gekeken ?? s.tijd ?? 0) >= verversS(s, o.deel) * 1000;
}

export function wachtMs(retryAfter: string | null, nu = Date.now()): number {
  let s = retryAfter ? Number(retryAfter) : NaN;
  if (!Number.isFinite(s)) {
    const t = retryAfter ? Date.parse(retryAfter) : NaN;
    s = Number.isFinite(t) ? (t - nu) / 1000 : 300;
  }
  return Math.round(Math.min(3600, Math.max(60, s)) * 1000);
}

const getal = (x: unknown, laag: number, hoog: number): number | undefined =>
  typeof x === "number" && Number.isFinite(x) && x >= laag && x <= hoog ? x : undefined;

/** AutoStand -> antwoord op POST /voertuig. Leeg als er geen accu bekend is of de stand te oud is. */
export function naarVoertuig(s: Bewaard | null, nu = Date.now()): Voertuig {
  if (!s || s.accu === undefined || !s.tijd) return {};
  const oud = Math.round((nu - s.tijd) / 1000);
  if (oud < 0 || oud > 86400) return {};
  const v: Voertuig = { accu_pct: Math.round(s.accu), energie_leeftijd_s: oud };
  const b = getal(s.bereikKm, 0, 2000); if (b !== undefined) v.bereik_km = Math.round(b);
  if (typeof s.laadt === "boolean") v.laadt = s.laadt;
  const kw = getal(s.vermogenKw, 0, 1000); if (kw !== undefined) v.laadvermogen_kw = kw;
  const l = getal(s.limiet, 0, 100); if (l !== undefined) v.laadlimiet_pct = Math.round(l);
  const vol = getal(s.volOverMin, 0, 6000); if (vol !== undefined && s.laadt) v.vol_over_min = Math.round(vol);
  const t = getal(s.buiten, -50, 60); if (t !== undefined) v.buiten_c = t;
  const km = getal(s.km, 0, 3_000_000); if (km !== undefined) v.km_stand = Math.round(km);
  if (s.voertuigId) v.voertuig_id = s.voertuigId.slice(0, 64);
  if (s.model) v.model = s.model.slice(0, 40);
  return v;
}

const UUR = new Intl.DateTimeFormat("nl-NL", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Amsterdam" });
const DAG = new Intl.DateTimeFormat("nl-NL", { day: "numeric", month: "short", timeZone: "Europe/Amsterdam" });
export function wanneer(t: number, nu = Date.now()): string {
  return DAG.format(new Date(nu)) === DAG.format(new Date(t)) ? UUR.format(new Date(t)) : `${DAG.format(new Date(t))} ${UUR.format(new Date(t))}`;
}

/** Voor de assistent: "accu 64% (ongeveer 250 km), laadt met 11 kW, vol over 95 min". */
export function zin(s: Bewaard): string {
  const d: string[] = [];
  if (s.accu !== undefined) d.push(`accu ${Math.round(s.accu)}%` + (s.bereikKm !== undefined ? ` (ongeveer ${Math.round(s.bereikKm)} km)` : ""));
  if (s.laadt) {
    d.push(s.vermogenKw ? `laadt met ${s.vermogenKw} kW` : "laadt");
    if (s.volOverMin) d.push(`vol over ${Math.round(s.volOverMin)} min`);
    if (s.limiet) d.push(`tot ${s.limiet}%`);
  } else if (s.aanDeLader) d.push("aan de lader, laadt niet");
  return d.join(", ");
}

/** Het scherm op Bolle: de accu groot met de ring, het bereik eronder, en Ververs. */
export function tegel(bron: Bron, s: Bewaard | null, nu = Date.now()): Blok {
  const ververs: Scherm = knoppen(bron.merk, [{ tekst: "Ververs", actie: "ververs", pictogram: "klok" }]);
  if (!s || s.accu === undefined || !s.tijd) {
    return { ...schermen(bron.merk, [kaarten(bron.merk, [{ titel: "Nog geen stand bekend", tekst: "Tik op Ververs" }]), ververs],
      { blok: "accu", kleur: bron.kleur }), waarde: "", regels: ["Nog geen stand bekend"] };
  }
  const accu = Math.round(s.accu);
  const bereik = s.bereikKm !== undefined ? `${Math.round(s.bereikKm)} km bereik` : undefined;
  const laden = s.laadt ? (s.vermogenKw ? `Laadt ${s.vermogenKw} kW` : "Laadt") : s.aanDeLader ? "Aan de lader" : undefined;
  const regels = [bereik, laden, `Stand van ${wanneer(s.tijd, nu)}`].filter((x): x is string => !!x);
  return {
    titel: bron.merk, waarde: `${accu}%`, meter: accu, regels,
    blok: "accu", kleur: bron.kleur,
    schermen: [waarde(bron.merk, `${accu}%`, { meter: accu, regel: bereik ?? laden ?? "" }), ververs],
  };
}

// ---------------------------------------------------------------- de app

export function maakAutoApp(bron: Bron, opties: { poort?: number } = {}) {
  const geheugen = new Map<string, Bewaard>();
  const gebruikt = new Map<string, number>();

  async function laatste(ctx: Context): Promise<Bewaard | null> {
    const g = geheugen.get(ctx.installatie);
    if (g) return g;
    try {
      const s = JSON.parse((await broker(ctx).opslag.lees("stand")) ?? "null") as Bewaard | null;
      if (s) geheugen.set(ctx.installatie, s);
      return s;
    } catch { return null; }
  }

  async function bewaar(ctx: Context, s: Bewaard): Promise<void> {
    geheugen.set(ctx.installatie, s);
    try { await broker(ctx).opslag.zet("stand", JSON.stringify(s)); } catch { /* alleen in het geheugen dan */ }
  }

  async function tel(ctx: Context): Promise<void> {
    const o = broker(ctx).opslag, maand = new Date().toISOString().slice(0, 7);
    let t = { maand, n: 0 };
    try {
      const x = JSON.parse((await o.lees("teller")) ?? "null") as typeof t | null;
      if (x && x.maand === maand) t = x;
    } catch { /* opnieuw */ }
    gebruikt.set(ctx.installatie, t.n);
    if (t.n >= bron.maandMax) throw new BudgetOp();
    t.n += bron.aanvragenPerKeer ?? 1;
    await o.zet("teller", JSON.stringify(t));
  }

  const vraag: Vraag = async (url, init = {}) => {
    const r = await fetch(url, {
      method: init.methode ?? "GET",
      headers: { Accept: "application/json", "User-Agent": `openBolle-app-${bron.merk.toLowerCase()}/1`,
        ...(init.body !== undefined ? { "Content-Type": "application/json" } : {}), ...init.headers },
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
      signal: AbortSignal.timeout(TIJDSLIMIET_MS),
    });
    if (!r.ok) throw new BronFout(r.status, r.status === 429 ? wachtMs(r.headers.get("retry-after")) : 0);
    return r.status === 204 ? {} : r.json();
  };

  async function haal(ctx: Context, vers = false): Promise<Bewaard | null> {
    const vorige = await laatste(ctx), nu = Date.now();
    if (vorige?.wachtTot && nu < vorige.wachtTot) { if (vers) throw new BronFout(429); return vorige; }
    if (!magKijken(vorige, nu, { vers, deel: (gebruikt.get(ctx.installatie) ?? 0) / bron.maandMax })) return vorige;
    const token = await broker(ctx).oauthToken();
    if (!token) throw new NietGekoppeld();
    await tel(ctx);
    try {
      const s = await bron.haal(token, vraag, vorige);
      const nieuw: Bewaard = { ...s, gekeken: Date.now() };
      await bewaar(ctx, nieuw);
      return nieuw;
    } catch (e) {
      if (e instanceof BronFout && e.status === 429) {
        await bewaar(ctx, { ...(vorige ?? {}), wachtTot: Date.now() + (e.wachtMs || 5 * MIN) });
      }
      throw e;
    }
  }

  function foutRegel(e: unknown): string {
    if (e instanceof NietGekoppeld) return "Nog niet gekoppeld: Menu > Apps";
    if (e instanceof BudgetOp) return "Maandtegoed op, volgende maand weer";
    if (e instanceof BronFout) {
      const eigen = bron.foutTekst?.(e.status);
      if (eigen) return eigen;
      if (e.status === 401) return "Koppeling verlopen: koppel opnieuw";
      if (e.status === 403) return "Geen toestemming voor deze gegevens";
      if (e.status === 404) return `Geen ${bron.merk} gevonden`;
      if (e.status === 429) return "Even te veel vragen, straks weer";
      return `${bron.merk} nu niet bereikbaar (${e.status})`;
    }
    if (e instanceof BrokerFout) return "Even geen verbinding met openBolle";
    return `${bron.merk} nu niet bereikbaar`;
  }

  async function status(ctx: Context, _a: Argumenten): Promise<string | { tekst: string; fout: boolean }> {
    try {
      const s = await haal(ctx, true);
      if (!s || s.accu === undefined) return `Van je ${bron.merk} is nog geen stand bekend.`;
      return `Je ${bron.merk} (stand van ${wanneer(s.tijd ?? Date.now())}): ${zin(s)}.`;
    } catch (e) { return { tekst: foutRegel(e) + ".", fout: true }; }
  }

  async function accu(ctx: Context): Promise<Blok> {
    try { return tegel(bron, await haal(ctx)); } catch (e) {
      const r = foutRegel(e);
      return { ...schermen(bron.merk, [kaarten(bron.merk, [{ titel: r }])], { blok: "accu", kleur: bron.kleur }), waarde: "", regels: [r] };
    }
  }

  async function actie(ctx: Context, a: Actie): Promise<string> {
    if (a.actie !== "ververs") return "Dat kan deze app niet";
    try {
      const s = await haal(ctx, true);
      return s?.accu !== undefined ? `Accu ${Math.round(s.accu)}%` + (s.bereikKm !== undefined ? `, ${Math.round(s.bereikKm)} km` : "") : "Bijgewerkt";
    } catch (e) { return foutRegel(e).slice(0, 40); }
  }

  async function voertuig(ctx: Context, wil: VoertuigWil[]): Promise<Voertuig> {
    if (!wil.includes("energie")) return {};
    try { return naarVoertuig(await haal(ctx)); } catch { return naarVoertuig(await laatste(ctx)); }
  }

  return maakPlugin({ tools: { status }, blokken: { accu }, actie, voertuig, ...(opties.poort ? { poort: opties.poort } : {}) });
}
