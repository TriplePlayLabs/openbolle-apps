/**
 * Tesla-app voor openBolle (TypeScript): accu, bereik, laden, slot en temperatuur via de Fleet API van Tesla.
 *
 * - De gebruiker brengt zijn eigen app bij Tesla mee (zie app.yaml, oauth.eigen_app). De broker doet het inloggen;
 *   deze app krijgt per aanroep alleen een kortlevend token (broker(ctx).oauthToken()).
 * - Tesla rekent per aanvraag (de gebruiker heeft $10 gratis tegoed per maand bij Tesla). Daarom:
 *     * een slapende auto wordt nooit vanzelf gewekt, alleen als de gebruiker daarom vraagt;
 *     * slim peilen (src/peilen.ts): rijden of laden hooguit eens per 5 min, wakker geparkeerd eens per 30 min (zodat
 *       hij kan inslapen), slapend eens per 20 min en daarna steeds langer tot een uur; bijna door het budget = rustiger;
 *     * de VIN wordt onthouden: daarna is één aanvraag genoeg (vehicle_data; 408 = hij slaapt), niet twee;
 *     * Tesla zegt 429: dan wacht de app de Retry-After af, ook als de gebruiker op Ververs tikt;
 *     * een teller per maand stopt bij MAAND_MAX aanvragen, ruim binnen het gratis tegoed.
 * - Tesla geeft afstanden in mijlen; Bolle toont kilometers.
 */
import { broker, BrokerFout, kaarten, maakPlugin, schermen, type Actie, type Argumenten, type Blok, type Context, type Voertuig, type VoertuigWil } from "./openbolle.js";
import { KLEUR, KNOPPEN, KOPPEL_REGEL, klaarSinds, nietGekoppeld, tegel, wanneer, zin, type Stand } from "./tegel.js";
import { extraVelden } from "./energie.js";
import { laadtNu, magKijken, wachtMs } from "./peilen.js";

const API = process.env.TESLA_API ?? "https://fleet-api.prd.eu.vn.cloud.tesla.com";   // TESLA_API alleen om lokaal te testen
const MIJL = 1.609344;
const MAAND_MAX = 3000;             // 500 data-aanvragen = $1 bij Tesla: 3000 = $6, binnen het tegoed van $10
const TIJDSLIMIET_MS = 6500;         // runtime.tijdslimiet_ms is 8000: houd ruimte over

class NietGekoppeld extends Error {}
class TeslaFout extends Error {
  constructor(readonly status: number, readonly wachtMs = 0) { super(`Tesla antwoordde ${status}`); }
}
class TegoedOp extends Error {}

const geheugen = new Map<string, Stand>();   // installatie -> laatste stand (sneller dan de opslag)
const verbruikt = new Map<string, number>();
const bezig = new Map<string, Promise<Stand & { wordtWakker?: boolean }>>();   // lopende lezing per installatie
const BUDGET_MS = Number(process.env.TESLA_BUDGET_MS ?? 5000);   // zo lang wacht een antwoord hooguit op Tesla  // installatie -> aanvragen deze maand (om rustiger aan te doen)

// ---------------------------------------------------------------- teller en opslag

function maand(): string {
  return new Date().toISOString().slice(0, 7);
}

async function tel(ctx: Context): Promise<void> {
  const o = broker(ctx).opslag;
  let t = { maand: maand(), n: 0 };
  try {
    const x = JSON.parse((await o.lees("teller")) ?? "null") as typeof t | null;
    if (x && x.maand === t.maand) t = x;
  } catch { /* begin opnieuw */ }
  verbruikt.set(ctx.installatie, t.n);
  if (t.n >= MAAND_MAX) throw new TegoedOp();
  t.n++;
  try { await o.zet("teller", JSON.stringify(t)); } catch { /* lezing in de achtergrond: aanroep voorbij, telt in het geheugen */ }
  verbruikt.set(ctx.installatie, t.n);
}

async function laatste(ctx: Context): Promise<Stand | null> {
  const g = geheugen.get(ctx.installatie);
  if (g) return g;
  try {
    const s = JSON.parse((await broker(ctx).opslag.lees("stand")) ?? "null") as Stand | null;
    if (s) geheugen.set(ctx.installatie, s);
    return s;
  } catch { return null; }
}

async function bewaar(ctx: Context, s: Stand): Promise<void> {
  geheugen.set(ctx.installatie, s);
  try { await broker(ctx).opslag.zet("stand", JSON.stringify(s)); } catch { /* alleen in het geheugen dan */ }
}

// ---------------------------------------------------------------- Tesla

async function tesla(ctx: Context, token: string, pad: string, methode = "GET"): Promise<Record<string, unknown>> {
  await tel(ctx);
  const r = await fetch(API + pad, {
    method: methode,
    headers: { Authorization: "Bearer " + token, Accept: "application/json", "User-Agent": "openBolle-app-tesla/1.0" },
    signal: AbortSignal.timeout(TIJDSLIMIET_MS - 1000),
  });
  if (!r.ok) throw new TeslaFout(r.status, r.status === 429 ? wachtMs(r.headers.get("retry-after")) : 0);
  const j = (await r.json()) as { response?: unknown };
  return (j.response ?? {}) as Record<string, unknown>;
}

const getal = (x: unknown): number | undefined => (typeof x === "number" && Number.isFinite(x) ? x : undefined);
const obj = (x: unknown): Record<string, unknown> => (x && typeof x === "object" ? (x as Record<string, unknown>) : {});

/** De stand van de auto. Slaapt hij, dan de laatst bekende (met slaapt: true), behalve met wakker = true. */
async function haal(ctx: Context, opties: { vers?: boolean; wakker?: boolean } = {}): Promise<Stand & { wordtWakker?: boolean }> {
  const vorige = await laatste(ctx);
  const nu = Date.now();
  if (vorige?.wachtTot && nu < vorige.wachtTot) {
    if (opties.vers || opties.wakker) throw new TeslaFout(429);
    return vorige;
  }
  if (!opties.wakker && !magKijken(vorige, nu, { vers: opties.vers, deel: (verbruikt.get(ctx.installatie) ?? 0) / MAAND_MAX })) return vorige!;

  const token = await broker(ctx).oauthToken();
  if (!token) throw new NietGekoppeld();
  // Eén lezing tegelijk per auto. Duurt Tesla langer dan BUDGET_MS (de eerste keer na het koppelen zoekt de app ook
  // de auto op), dan antwoordt de app meteen met de vorige stand of "even geduld" en loopt de lezing door: de stand
  // staat er dan bij de volgende vraag. Zo blijft elk antwoord binnen de tijdslimiet van de broker (8 s).
  const sleutel = ctx.installatie + (opties.wakker ? ":wekken" : "");
  let p = bezig.get(sleutel);
  if (!p) {
    p = kijk(ctx, token, vorige, opties.wakker === true).catch((e: unknown) => {
      if (e instanceof TeslaFout && e.status === 429 && e.wachtMs) {    // onthouden, zodat niemand Tesla nog lastigvalt
        geheugen.set(ctx.installatie, { ...(vorige ?? { tijd: 0, naam: "je Tesla", slaapt: false }), wachtTot: Date.now() + e.wachtMs });
      }
      throw e;
    }).finally(() => bezig.delete(sleutel));
    p.catch(() => { /* fout komt bij wie wacht; in de achtergrond niets */ });
    bezig.set(sleutel, p);
  }
  let klok: NodeJS.Timeout | undefined;
  const opTijd = await Promise.race([p, new Promise<null>((ok) => { klok = setTimeout(() => ok(null), BUDGET_MS); })]);
  clearTimeout(klok);
  if (opTijd) return opTijd;
  return { ...(vorige ?? { tijd: 0, naam: "je Tesla", slaapt: false }), bezig: true };
}

/** De lijst van auto's: alleen als we de VIN nog niet kennen (of hij niet meer klopt). */
async function zoekAuto(ctx: Context, token: string): Promise<{ vin: string; naam: string; online: boolean }> {
  const lijst = await tesla(ctx, token, "/api/1/vehicles");
  const auto = obj((Array.isArray(lijst) ? lijst : [])[0]);
  const vin = typeof auto.vin === "string" ? auto.vin : "";
  if (!vin) throw new TeslaFout(404);
  return { vin, naam: (typeof auto.display_name === "string" && auto.display_name) || "je Tesla", online: auto.state === "online" };
}

const DATA = encodeURIComponent("charge_state;climate_state;drive_state;vehicle_state;vehicle_config");

async function kijk(ctx: Context, token: string, vorige: Stand | null, wakker: boolean): Promise<Stand & { wordtWakker?: boolean }> {
  let vin = vorige?.vin ?? "", naam = vorige?.naam ?? "je Tesla";
  const slaapt = (): Stand & { wordtWakker?: boolean } => {
    const s: Stand = { ...(vorige ?? { tijd: 0 }), naam, vin: vin || vorige?.vin, slaapt: true, gekeken: Date.now(),
      slaapReeks: (vorige?.slaapt ? vorige.slaapReeks ?? 1 : 0) + 1, wachtTot: undefined, rijdt: false };
    geheugen.set(ctx.installatie, s);
    return s;
  };
  if (!vin) {
    const a = await zoekAuto(ctx, token);
    vin = a.vin; naam = a.naam;
    if (!a.online && !wakker) return slaapt();
  }
  let d: Record<string, unknown>;
  try {
    // vehicle_data maakt een slapende auto niet wakker: hij antwoordt dan 408. Eén aanvraag in plaats van twee.
    d = await tesla(ctx, token, `/api/1/vehicles/${encodeURIComponent(vin)}/vehicle_data?endpoints=${DATA}`);
  } catch (e) {
    if (e instanceof TeslaFout && e.status === 408) {
      if (!wakker) return slaapt();
      await tesla(ctx, token, `/api/1/vehicles/${encodeURIComponent(vin)}/wake_up`, "POST");   // alleen na Wekken
      return { ...slaapt(), wordtWakker: true };
    }
    if (e instanceof TeslaFout && e.status === 404 && vorige?.vin) {      // andere auto in het account: opnieuw zoeken
      const leeg: Stand = { tijd: 0, naam: "je Tesla", slaapt: false };
      geheugen.set(ctx.installatie, leeg);
      return kijk(ctx, token, leeg, wakker);
    }
    throw e;
  }
  return await stand(ctx, d, vorige, vin, naam);
}

async function stand(ctx: Context, d: Record<string, unknown>, vorige: Stand | null, vin: string, naam: string): Promise<Stand> {
  const c = obj(d.charge_state), k = obj(d.climate_state), r = obj(d.drive_state), v = obj(d.vehicle_state), cfg = obj(d.vehicle_config);
  const bereik = getal(c.battery_range), km = getal(v.odometer);
  // Van drive_state lezen we alleen de versnelling: de plek staat er zonder het recht vehicle_location niet in,
  // en deze app vraagt dat recht niet.
  const versnelling = typeof r.shift_state === "string" ? r.shift_state : "";
  const s: Stand = {
    tijd: Date.now(), gekeken: Date.now(), slaapt: false, slaapReeks: 0,
    naam: (typeof d.display_name === "string" && d.display_name) || naam,
    accu: getal(c.battery_level),
    bereikKm: bereik !== undefined ? Math.round(bereik * MIJL) : undefined,
    laden: typeof c.charging_state === "string" ? c.charging_state : undefined,
    vermogenKw: getal(c.charger_power),
    volOverMin: getal(c.minutes_to_full_charge),
    limiet: getal(c.charge_limit_soc),
    opSlot: typeof v.locked === "boolean" ? v.locked : undefined,
    aanwezig: typeof v.is_user_present === "boolean" ? v.is_user_present : undefined,
    binnen: getal(k.inside_temp),
    buiten: getal(k.outside_temp),
    klimaat: typeof k.is_climate_on === "boolean" ? k.is_climate_on : undefined,
    km: km !== undefined ? Math.round(km * MIJL) : undefined,
    carType: typeof cfg.car_type === "string" ? cfg.car_type.slice(0, 20) : vorige?.carType,
    rijdt: ["D", "R", "N"].includes(versnelling),
    vin,
  };
  s.klaarSinds = klaarSinds(vorige, s);
  await bewaar(ctx, s);
  return s;
}

// ---------------------------------------------------------------- tekst

function foutTekst(e: unknown): string {
  if (e instanceof NietGekoppeld) return "De app Tesla is nog niet gekoppeld. Koppel hem in de openBolle-app, of op openBolle: Menu, Apps, Tesla, Koppelen, en scan de QR-code.";
  if (e instanceof TegoedOp) return `Deze maand zijn al ${MAAND_MAX} aanvragen bij Tesla gedaan. Om je Tesla-tegoed te sparen wacht ik tot volgende maand.`;
  if (e instanceof TeslaFout) {
    if (e.status === 401) return "Tesla accepteert de koppeling niet meer. Koppel de app opnieuw in de openBolle-app, of op openBolle (Menu, Apps, Tesla).";
    if (e.status === 403) return "Tesla geeft geen toegang. Heb je bij het inloggen toestemming gegeven voor de gegevens van je auto?";
    if (e.status === 404) return "Ik vind geen Tesla bij dit account.";
    if (e.status === 412) return "Tesla vraagt eerst om de app bij hen in orde te maken (domein of betaalgegevens). Zie de uitleg van de app Tesla.";
    if (e.status === 429) return "Tesla vraagt om even te wachten. Probeer het over een paar minuten.";
    return `Tesla is nu niet bereikbaar (${e.status}).`;
  }
  if (e instanceof BrokerFout) return "Even geen verbinding met openBolle.";
  return "Tesla is nu niet bereikbaar.";
}

/** Kort, voor het scherm: elke regel past op één regel van openBolle. */
function foutRegels(e: unknown): string[] {
  if (e instanceof NietGekoppeld) return [KOPPEL_REGEL];
  if (e instanceof TegoedOp) return [`${MAAND_MAX} aanvragen deze maand`, "Tegoed bij Tesla gespaard", "Volgende maand weer"];
  if (e instanceof TeslaFout) {
    if (e.status === 401) return ["Koppeling verlopen", "Koppel opnieuw: Menu > Apps"];
    if (e.status === 403) return ["Tesla geeft geen toegang", "Koppel opnieuw: Menu > Apps"];
    if (e.status === 404) return ["Geen Tesla in dit account"];
    if (e.status === 412) return ["Je app bij Tesla is niet klaar", "Zie de uitleg van de app"];
    if (e.status === 429) return ["Even te veel vragen aan Tesla", "Probeer het zo opnieuw"];
    return [`Tesla nu niet bereikbaar (${e.status})`];
  }
  if (e instanceof BrokerFout) return ["Even geen verbinding", "met openBolle"];
  return ["Tesla nu niet bereikbaar"];
}

// ---------------------------------------------------------------- tool en scherm

async function status(ctx: Context, args: Argumenten): Promise<string | { tekst: string; fout: boolean }> {
  try {
    const s = await haal(ctx, { vers: true, wakker: args.wakker_maken === true });
    const naam = s.naam === "je Tesla" ? "Je Tesla" : s.naam;
    if (s.bezig && s.accu === undefined) return `Ik haal de stand van ${naam} op bij Tesla. Vraag het over een halve minuut nog eens.`;
    if (s.wordtWakker) {
      return `Ik maak ${naam} wakker. Dat duurt meestal een halve minuut; vraag het daarna nog eens.` +
        (s.tijd ? ` Laatst bekend (${wanneer(s.tijd)}): ${zin(s)}.` : "");
    }
    if (s.slaapt) {
      const oud = s.tijd && s.accu !== undefined ? ` Laatst bekend (${wanneer(s.tijd)}): ${zin(s)}.` : "";
      return `${naam} slaapt.${oud} Wil je de stand van nu? Dan maak ik hem wakker; dat kost een paar cent van je eigen Tesla-tegoed.`;
    }
    return `${naam}: ${zin(s) || "geen gegevens"}.`;
  } catch (e) {
    return { tekst: foutTekst(e), fout: true };
  }
}

async function accu(ctx: Context): Promise<Blok> {
  try {
    return tegel(await haal(ctx));
  } catch (e) {
    if (e instanceof NietGekoppeld) return nietGekoppeld();       // geen kaart: de openBolle-app heeft al een koppelvak
    const r = foutRegels(e);
    return { ...schermen("Tesla", [kaarten("Tesla", [{ titel: r[0]!, ...(r[1] ? { tekst: r[1] } : {}) }]), KNOPPEN], { blok: "accu", kleur: KLEUR }),
      waarde: "", regels: r };
  }
}

/**
 * Een tik op Bolle (recht vragen:stellen; nooit tijdens het rijden, dat weigert de broker al). Alleen wat deze app
 * echt kan met zijn leesrechten bij Tesla: nu kijken, of een slapende auto wekken. Antwoord: hooguit 40 tekens.
 */
async function actie(ctx: Context, a: Actie): Promise<string> {
  try {
    if (a.actie === "ververs") {
      const s = await haal(ctx, { vers: true });
      if (s.bezig && s.accu === undefined) return "Even geduld, Tesla wordt gelezen";
      if (s.slaapt) return s.accu !== undefined ? `Slaapt, laatst ${s.accu}%` : "De auto slaapt";
      return s.accu !== undefined ? `Accu ${s.accu}%` + (s.bereikKm !== undefined ? `, ${s.bereikKm} km` : "") : "Bijgewerkt";
    }
    if (a.actie === "wekken") {
      const s = await haal(ctx, { wakker: true });
      return s.wordtWakker ? "Tesla wordt wakker" : "Tesla is al wakker";
    }
    return "Dat kan deze app niet";
  } catch (e) {
    return foutRegels(e)[0]!;
  }
}

/**
 * Accu en bereik voor Bolle en de openBolle-app (recht voertuig:energie): laadpalen voorstellen als de accu bijna
 * leeg is, en de route met laadstops. Alleen wat Tesla geeft; het platform leert verbruik en laadsnelheid.
 * Bolle vraagt dit hooguit eens per minuut; dit antwoord komt uit dezelfde stand als de tegel (slim peilen,
 * src/peilen.ts; een slapende auto wordt nooit gewekt). Lukt het niet: {} (Bolle waarschuwt dan niet).
 */
async function voertuig(ctx: Context, wil: VoertuigWil[]): Promise<Voertuig> {
  if (!wil.includes("energie")) return {};
  try {
    const s = await haal(ctx);
    if (s.accu === undefined || !s.tijd) return {};
    const oud = Math.round((Date.now() - s.tijd) / 1000);
    if (oud < 0 || oud > 86400) return {};
    return {
      accu_pct: s.accu,
      ...(s.bereikKm !== undefined ? { bereik_km: s.bereikKm } : {}),
      laadt: laadtNu(s.laden),
      energie_leeftijd_s: oud,
      ...extraVelden(s),        // kilometerstand, laadvermogen, laadgrens, buiten, VIN en model; leren doet het platform
    };
  } catch {
    return {};
  }
}

maakPlugin({ tools: { status }, blokken: { accu }, actie, voertuig });
