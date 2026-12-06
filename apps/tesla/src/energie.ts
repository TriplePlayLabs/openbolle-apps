/**
 * Wat de Tesla over zijn accu weet, in de vaste vorm van voertuig:energie (zie "Gegevens van de auto" in de
 * documentatie en docs/EV-ROUTE.md van openBolle). Alleen rekenen, geen netwerk: zo is dit te testen.
 *
 * Deze app geeft alleen door wat Tesla zelf geeft (vehicle_data, al in de ene aanvraag die de app toch doet):
 *   charge_state: battery_level (%), battery_range (mijl), charger_power (kW), charge_limit_soc (%), charging_state, minutes_to_full_charge;
 *   climate_state: outside_temp (°C); vehicle_state: odometer (mijl); vehicle_config: car_type; en de VIN.
 * Leren (verbruik per km, laadsnelheid per vermogen, de echte accugrootte) doet het platform, voor elk merk
 * hetzelfde; daarvoor zijn km_stand, laadvermogen_kw, voertuig_id en model genoeg. Een tabel met accu's per
 * type hoort hier dus niet meer: die heeft het platform als terugval voor de eerste rit.
 */
import type { Voertuig } from "./openbolle.js";

const MIJL = 1.609344;
const laadt = (l?: string) => l === "Charging" || l === "Starting";

export interface Accu {
  accu?: number; bereikKm?: number; km?: number; laden?: string; vermogenKw?: number; limiet?: number; buiten?: number;
  carType?: string; vin?: string; volOverMin?: number;
}

const MODEL: Record<string, string> = {
  model3: "Tesla Model 3", modely: "Tesla Model Y", models: "Tesla Model S", modelx: "Tesla Model X",
  cybertruck: "Tesla Cybertruck",
};

/** car_type van Tesla -> merk en model zoals het platform ze vergelijkt ("Tesla Model 3"). */
export function modelNaam(carType?: string): string | undefined {
  const t = carType?.toLowerCase().replace(/[^a-z0-9]/g, "");
  if (!t) return undefined;
  return MODEL[t] ?? `Tesla ${t}`.slice(0, 40);
}

/** De velden voor POST /voertuig naast accu_pct, bereik_km, laadt en energie_leeftijd_s. Alleen wat de auto geeft. */
export function extraVelden(s: Accu): Voertuig {
  const uit: Voertuig = {};
  if (s.km !== undefined && s.km >= 0) uit.km_stand = s.km;
  if (s.vermogenKw !== undefined && s.vermogenKw >= 0) uit.laadvermogen_kw = s.vermogenKw;
  if (s.limiet !== undefined) uit.laadlimiet_pct = s.limiet;
  if (laadt(s.laden) && s.volOverMin !== undefined && s.volOverMin >= 0) uit.vol_over_min = Math.round(s.volOverMin);
  if (s.buiten !== undefined && s.buiten >= -50 && s.buiten <= 60) uit.buiten_c = s.buiten;
  if (s.vin) uit.voertuig_id = s.vin.slice(0, 64);           // het platform bewaart alleen een hash
  const m = modelNaam(s.carType);
  if (m) uit.model = m;
  return uit;
}

export const mijlNaarKm = (m: number) => m * MIJL;
