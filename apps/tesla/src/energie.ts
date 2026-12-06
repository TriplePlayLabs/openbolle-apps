/**
 * Wat de Tesla over zijn accu en verbruik weet, in de vaste vorm van voertuig:energie (zie "Gegevens van de auto" in
 * de documentatie en docs/EV-ROUTE.md van openBolle). Alleen rekenen, geen netwerk: zo is dit te testen.
 *
 * Wat de Fleet API echt geeft (vehicle_data, al in de ene aanvraag die de app toch doet):
 *   charge_state: battery_level (%), battery_range (mijl, "rated", in Europa op WLTP gebaseerd), charger_power (kW),
 *   charge_limit_soc (%), charging_state; climate_state: outside_temp (°C); vehicle_state: odometer (mijl);
 *   vehicle_config: car_type ("model3", "modely", ...).
 * Wat hij NIET geeft: de bruikbare accu in kWh en het verbruik van een rit. Daarom:
 *   - accu_kwh en max_dc_kw uit een kleine tabel per type (accu_kwh_bron "model-tabel");
 *   - wltp_km = het opgegeven bereik bij 100% (battery_range / battery_level x 100);
 *   - verbruik_wh_km geleerd uit de eigen ritten: daling van de accu tegen de gereden km tussen twee standen zonder
 *     laden (verbruik_bron "geleerd"), pas na LEER_MIN_KM.
 */
import type { Voertuig } from "./openbolle.js";

const MIJL = 1.609344;

/** car_type -> [bruikbare kWh, max DC kW] (grote uitvoering; kleine accu: zie hieronder). */
const TYPE: Record<string, [number, number]> = {
  model3: [75, 250], modely: [75, 250], models: [95, 250], modelx: [95, 250], cybertruck: [123, 325],
};
const KLEIN: Record<string, [number, number]> = { model3: [57, 170], modely: [57, 170] };
const KLEIN_ONDER_KM = 470;           // opgegeven bereik bij 100% korter dan dit: de kleine accu (Standard Range)

export const LEER_MIN_KM = 100;       // pas na zoveel gemeten km geven we een geleerd verbruik door
const LEER_STUK_KM = 40;              // een meting telt vanaf zoveel km zonder laden
const LEER_GEWICHT = 0.3;             // nieuwe meting telt voor 30% mee (glijdend gemiddelde)

export interface Accu {
  accu?: number; bereikKm?: number; km?: number; laden?: string; vermogenKw?: number; limiet?: number; buiten?: number;
  carType?: string;
}

export interface Leer {
  km?: number; accu?: number;           // beginpunt van de lopende meting
  whKm?: number; gemetenKm: number;     // geleerd verbruik en over hoeveel km
}

/** Opgegeven bereik bij een volle accu, in km. */
export function wltpKm(s: Accu): number | undefined {
  if (s.accu === undefined || s.bereikKm === undefined || s.accu < 10) return undefined;
  const v = Math.round(s.bereikKm / s.accu * 100);
  return v >= 10 && v <= 1500 ? v : undefined;
}

export function typeGegevens(s: Accu): [number, number] | undefined {
  const t = s.carType?.toLowerCase();
  if (!t) return undefined;
  const w = wltpKm(s);
  if (KLEIN[t] && w !== undefined && w < KLEIN_ONDER_KM) return KLEIN[t];
  return TYPE[t];
}

/** Volgende leerstand na een nieuwe stand van de auto. */
export function leer(vorige: Leer | undefined, s: Accu, kwh: number | undefined): Leer {
  const l: Leer = { gemetenKm: 0, ...(vorige ?? {}) };
  if (s.accu === undefined || s.km === undefined) return l;
  const laadt = s.laden === "Charging" || s.laden === "Starting";
  if (l.km === undefined || l.accu === undefined || laadt || s.accu > l.accu || s.km < l.km) {
    return { ...l, km: s.km, accu: s.accu };                 // opnieuw beginnen (geladen, of eerste stand)
  }
  const dKm = s.km - l.km, dPct = l.accu - s.accu;
  if (dKm < LEER_STUK_KM || !kwh) return l;
  const meting = dPct / 100 * kwh * 1000 / dKm;
  const nieuw: Leer = { km: s.km, accu: s.accu, gemetenKm: l.gemetenKm, whKm: l.whKm };
  if (meting >= 80 && meting <= 450) {
    nieuw.whKm = l.whKm === undefined ? meting : l.whKm * (1 - LEER_GEWICHT) + meting * LEER_GEWICHT;
    nieuw.gemetenKm = l.gemetenKm + dKm;
  }
  return nieuw;
}

/** De extra velden voor POST /voertuig (naast accu_pct, bereik_km, laadt en energie_leeftijd_s). */
export function extraVelden(s: Accu, l?: Leer): Voertuig {
  const uit: Voertuig = {};
  const tg = typeGegevens(s);
  if (tg) { uit.accu_kwh = tg[0]; uit.max_dc_kw = tg[1]; uit.accu_kwh_bron = "model-tabel"; }
  const w = wltpKm(s);
  if (w !== undefined) uit.wltp_km = w;
  if (s.vermogenKw !== undefined && s.vermogenKw >= 0) uit.laadvermogen_kw = s.vermogenKw;
  if (s.limiet !== undefined) uit.laadlimiet_pct = s.limiet;
  if (s.buiten !== undefined && s.buiten >= -50 && s.buiten <= 60) uit.buiten_c = s.buiten;
  if (l?.whKm !== undefined && l.gemetenKm >= LEER_MIN_KM) { uit.verbruik_wh_km = Math.round(l.whKm); uit.verbruik_bron = "geleerd"; }
  return uit;
}

export const mijlNaarKm = (m: number) => m * MIJL;
