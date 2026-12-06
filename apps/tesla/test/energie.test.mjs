// Tests zonder netwerk: de extra velden van voertuig:energie en het leren van het verbruik (src/energie.ts).
import { test } from "node:test";
import assert from "node:assert/strict";
import { extraVelden, leer, LEER_MIN_KM, typeGegevens, wltpKm } from "../dist/energie.js";

const stand = { accu: 50, bereikKm: 310, km: 40000, laden: "Disconnected", vermogenKw: 0, limiet: 80, buiten: 6.5, carType: "model3" };

test("opgegeven bereik bij 100% en accu per type", () => {
  assert.equal(wltpKm(stand), 620);
  assert.deepEqual(typeGegevens(stand), [75, 250]);
  assert.deepEqual(typeGegevens({ ...stand, bereikKm: 220 }), [57, 170]);     // Standard Range
  assert.equal(typeGegevens({ ...stand, carType: undefined }), undefined);
  assert.equal(wltpKm({ ...stand, accu: 3 }), undefined);                     // te weinig om op te schalen
});

test("extra velden: alleen wat de auto echt geeft", () => {
  assert.deepEqual(extraVelden(stand), { accu_kwh: 75, max_dc_kw: 250, accu_kwh_bron: "model-tabel", wltp_km: 620,
    laadvermogen_kw: 0, laadlimiet_pct: 80, buiten_c: 6.5 });
  assert.deepEqual(extraVelden({ accu: 50 }), {});
});

test("verbruik leren: daling tegen km, opnieuw na laden, pas na genoeg km", () => {
  let l = leer(undefined, stand, 75);
  assert.equal(l.km, 40000);
  l = leer(l, { ...stand, km: 40020, accu: 48 }, 75);                     // te kort: wacht
  assert.equal(l.whKm, undefined);
  l = leer(l, { ...stand, km: 40060, accu: 42 }, 75);                     // 8% van 75 kWh over 60 km = 100 Wh/km
  assert.equal(Math.round(l.whKm), 100);
  assert.equal(l.gemetenKm, 60);
  assert.equal(extraVelden(stand, l).verbruik_wh_km, undefined);           // nog geen LEER_MIN_KM
  l = leer(l, { ...stand, km: 40160, accu: 22 }, 75);                     // 20% over 100 km = 150 Wh/km
  assert.equal(Math.round(l.whKm), 115);                                    // 0,7 x 100 + 0,3 x 150
  assert.ok(l.gemetenKm >= LEER_MIN_KM);
  assert.deepEqual([extraVelden(stand, l).verbruik_wh_km, extraVelden(stand, l).verbruik_bron], [115, "geleerd"]);
  const na = leer(l, { ...stand, km: 40170, accu: 80, laden: "Charging" }, 75);   // geladen: nieuw beginpunt
  assert.deepEqual([na.km, na.accu, Math.round(na.whKm)], [40170, 80, 115]);
});

test("onzin telt niet mee", () => {
  let l = leer(undefined, stand, 75);
  l = leer(l, { ...stand, km: 40100, accu: 49 }, 75);                      // 1% over 100 km = 7,5 Wh/km: onzin
  assert.equal(l.whKm, undefined);
});
