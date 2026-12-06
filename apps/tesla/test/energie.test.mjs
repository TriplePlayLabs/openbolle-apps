// Tests zonder netwerk: de velden van voertuig:energie (src/energie.ts). Leren doet het platform, niet deze app.
import { test } from "node:test";
import assert from "node:assert/strict";
import { extraVelden, modelNaam } from "../dist/energie.js";

const stand = { accu: 50, bereikKm: 310, km: 40000, laden: "Disconnected", vermogenKw: 0, limiet: 80, buiten: 6.5,
  carType: "model3", vin: "5YJ3E1EA7KF000000" };

test("alleen wat de auto echt geeft", () => {
  assert.deepEqual(extraVelden(stand), { km_stand: 40000, laadvermogen_kw: 0, laadlimiet_pct: 80, buiten_c: 6.5,
    voertuig_id: "5YJ3E1EA7KF000000", model: "Tesla Model 3" });
  assert.deepEqual(extraVelden({ accu: 50 }), {});
});

test("geen accutabel en geen geleerd verbruik meer in de app", () => {
  const v = extraVelden(stand);
  for (const k of ["accu_kwh", "max_dc_kw", "wltp_km", "verbruik_wh_km", "accu_kwh_bron", "verbruik_bron"]) assert.equal(k in v, false, k);
});

test("modelnaam voor het gemiddelde per model", () => {
  assert.equal(modelNaam("modely"), "Tesla Model Y");
  assert.equal(modelNaam("Model_3"), "Tesla Model 3");
  assert.equal(modelNaam("lodestar"), "Tesla lodestar");
  assert.equal(modelNaam(undefined), undefined);
});

test("onzin valt weg", () => {
  assert.deepEqual(extraVelden({ km: -1, vermogenKw: -3, buiten: 99 }), {});
});

test("tijd tot vol alleen tijdens het laden", () => {
  assert.equal(extraVelden({ ...stand, laden: "Charging", volOverMin: 95.4 }).vol_over_min, 95);
  assert.equal("vol_over_min" in extraVelden({ ...stand, laden: "Complete", volOverMin: 0 }), false);
});
