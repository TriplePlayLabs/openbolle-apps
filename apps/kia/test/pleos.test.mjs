// Tests zonder netwerk: het omzetten van Pleos-antwoorden (src/pleos.ts) naar de vaste vorm.
import { test } from "node:test";
import assert from "node:assert/strict";
import { kiesAuto, naarStand } from "../dist/pleos.js";
import { naarVoertuig } from "../dist/auto.js";

const NU = Date.parse("2026-12-06T12:00:00Z");

test("gedeelde auto kiezen uit /vehicles/consent", () => {
  assert.deepEqual(kiesAuto({ data: { vehicles: [{ vin: "KNAC000000000001", name: "CV", sellname: "EV6" }] } }),
    { vin: "KNAC000000000001", model: "Kia EV6" });
  assert.equal(kiesAuto({ data: { vehicles: [] } }), undefined);
  assert.equal(kiesAuto({}), undefined);
});

test("batterij naar de vaste vorm: alleen bevestigde velden", () => {
  const s = naarStand({ data: { stateOfCharge: 57, charging: true, iets: "anders" } }, "VIN1", "Kia EV6", NU);
  assert.deepEqual(s, { tijd: NU, voertuigId: "VIN1", accu: 57, laadt: true, model: "Kia EV6" });
  assert.deepEqual(naarVoertuig(s, NU + 30_000), { accu_pct: 57, energie_leeftijd_s: 30, laadt: true, voertuig_id: "VIN1", model: "Kia EV6" });
});

test("tijdstip van de meting gebruiken als het er is; onzin valt weg", () => {
  const s = naarStand({ data: { stateOfCharge: 140, timestamp: "2026-12-06T11:00:00Z" } }, "VIN1", undefined, NU);
  assert.equal(s.tijd, Date.parse("2026-12-06T11:00:00Z"));
  assert.equal(s.accu, undefined);
  assert.deepEqual(naarVoertuig(s, NU), {});
});
