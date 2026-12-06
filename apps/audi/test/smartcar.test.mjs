// Tests zonder netwerk: het omzetten van een Smartcar-antwoord (src/smartcar.ts) en de kern (src/auto.ts).
import { test } from "node:test";
import assert from "node:assert/strict";
import { naarStand, bron } from "../dist/smartcar.js";
import { magKijken, naarVoertuig, tegel, verversS, VERS } from "../dist/auto.js";

const NU = Date.parse("2026-12-06T12:00:00Z");
const batch = { responses: [
  { path: "/battery", code: 200, body: { percentRemaining: 0.643, range: 251.6 }, headers: { "sc-data-age": "2026-12-06T11:50:00Z" } },
  { path: "/charge", code: 200, body: { isPluggedIn: true, state: "CHARGING" } },
  { path: "/charge/limit", code: 409, body: { type: "COMPATIBILITY" } },
  { path: "/odometer", code: 200, body: { distance: 12345.6 } },
] };

test("Smartcar-antwoord naar de vaste vorm, met de leeftijd van de auto zelf", () => {
  const s = naarStand(batch, "sc-1", "Audi Q4 e-tron", NU);
  assert.deepEqual(s, { tijd: Date.parse("2026-12-06T11:50:00Z"), voertuigId: "sc-1", accu: 64.3, bereikKm: 252,
    laadt: true, aanDeLader: true, km: 12346, model: "Audi Q4 e-tron" });
  assert.deepEqual(naarVoertuig(s, NU), { accu_pct: 64, energie_leeftijd_s: 600, bereik_km: 252, laadt: true,
    km_stand: 12346, voertuig_id: "sc-1", model: "Audi Q4 e-tron" });
});

test("een kapot of leeg antwoord geeft niets, geen onzin", () => {
  assert.deepEqual(naarVoertuig(naarStand({}, "sc-1", undefined, NU), NU), {});
  assert.deepEqual(naarVoertuig(naarStand({ responses: [{ path: "/battery", code: 500 }] }, "x", undefined, NU), NU), {});
});

test("zuinig: laden vaker dan stilstaan, Ververs mag altijd, budget bijna op = rustiger", () => {
  assert.equal(verversS({ laadt: true }), VERS.laadtS);
  assert.equal(verversS({ laadt: false }), VERS.rustS);
  assert.equal(verversS({}, 0.95), 4 * VERS.rustS);
  const s = { tijd: NU - 60_000, gekeken: NU - 60_000 };
  assert.equal(magKijken(s, NU), false);
  assert.equal(magKijken(s, NU, { vers: true }), true);
  assert.equal(magKijken({ ...s, wachtTot: NU + 1 }, NU, { vers: true }), false);
});

test("scherm: accu groot, bereik eronder, Ververs", () => {
  const b = tegel(bron, naarStand(batch, "sc-1", "Audi Q4 e-tron", NU), NU);
  assert.equal(b.waarde, "64%");
  assert.equal(b.kleur, "#BB0A30");
  assert.equal(b.schermen.length, 2);
  assert.equal(tegel(bron, null).regels[0], "Nog geen stand bekend");
});
