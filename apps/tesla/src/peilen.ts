/**
 * Hoe vaak de app bij Tesla kijkt (slim peilen). Alleen rekenen, geen netwerk: zo is dit te testen.
 *
 * De app kijkt nooit uit zichzelf: alleen als Bolle, de openBolle-app of de broker iets vraagt (tegel, /voertuig,
 * een tik). Deze functie zegt hoe lang de vorige stand goed genoeg is. Daarbinnen komt het antwoord uit de cache en
 * gaat er niets naar Tesla. Een slapende auto wordt nooit gewekt (alleen met de knop Wekken).
 *
 * Waarom Fleet Telemetry (streaming) hier niet staat: dat vraagt een eigen server die de auto's zelf laten verbinden
 * (mTLS), een virtuele sleutel van onze app in elke auto en een ondertekende fleet_telemetry_config via de
 * vehicle-command-proxy. Met de eigen app per gebruiker (eigen Client ID, eigen tegoed) is dat nu te zwaar; zie
 * docs/EV-ROUTE.md in openBolle. Peilen met deze regels is goedkoop genoeg.
 */

const MIN = 60;

export const PEIL = {
  actiefS: 5 * MIN,          // rijden: de auto is wakker, een vraag kost niets extra aan accu
  ladenS: 1 * MIN,           // laden: elke minuut, zodat de openBolle-app "Genoeg geladen" op tijd zegt (wakker, ~30 vragen per laadbeurt)
  wakkerS: 30 * MIN,         // geparkeerd en wakker: met rust laten, zodat hij in slaap valt (Tesla raadt dat aan)
  slaapS: 20 * MIN,          // slaapt: eerst na 20 min weer kijken, dan steeds langer
  slaapMaxS: 60 * MIN,       // ... tot hooguit een uur
} as const;

export interface PeilStand {
  gekeken?: number;          // ms: wanneer we het laatst bij Tesla keken (ook als de auto sliep)
  tijd: number;              // ms: wanneer de gegevens bij de auto zijn opgehaald
  slaapt: boolean;
  slaapReeks?: number;       // zoveel keer achter elkaar sliep hij toen we keken
  laden?: string;
  rijdt?: boolean;           // drive_state.shift_state D, R of N
  wachtTot?: number;         // ms: Tesla zei 429 met Retry-After; tot dan niets vragen
}

export const laadtNu = (laden?: string) => laden === "Charging" || laden === "Starting";

/** Hoe lang (s) de stand meegaat. `deel` = welk deel van het maandbudget op is (0..1): bijna op = rustiger aan. */
export function verversS(s: PeilStand, deel = 0): number {
  let t: number;
  if (s.slaapt) t = Math.min(PEIL.slaapMaxS, PEIL.slaapS * 2 ** Math.max(0, (s.slaapReeks ?? 1) - 1));
  else if (laadtNu(s.laden)) t = PEIL.ladenS;
  else if (s.rijdt) t = PEIL.actiefS;
  else t = PEIL.wakkerS;
  if (deel >= 0.9) t *= 4;
  else if (deel >= 0.7) t *= 2;
  return t;
}

/** Mag de app nu bij Tesla kijken? `vers` = de gebruiker vraagt het zelf (Ververs, de assistent, Wekken). */
export function magKijken(s: PeilStand | null, nu: number, opties: { vers?: boolean; deel?: number } = {}): boolean {
  if (!s) return true;
  if (s.wachtTot && nu < s.wachtTot) return false;                  // Tesla vroeg om te wachten: ook niet op verzoek
  if (opties.vers) return true;
  return nu - (s.gekeken ?? s.tijd) >= verversS(s, opties.deel) * 1000;
}

/** Retry-After van Tesla (seconden of een datum) -> ms om te wachten; begrensd op 1 min .. 1 uur. */
export function wachtMs(retryAfter: string | null, nu = Date.now()): number {
  let s = retryAfter ? Number(retryAfter) : NaN;
  if (!Number.isFinite(s)) {
    const t = retryAfter ? Date.parse(retryAfter) : NaN;
    s = Number.isFinite(t) ? (t - nu) / 1000 : 300;
  }
  return Math.round(Math.min(3600, Math.max(60, s)) * 1000);
}
