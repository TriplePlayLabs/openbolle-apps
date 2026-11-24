// Tests zonder netwerk: opgenomen vormen van de antwoorden van myAudi door de lezer en de zinnen.
// Draaien: npm test   (bouwt eerst met tsc, test dan dist/)
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { AlleenFouten, laadTekst, leesAutos, leesPlek, leesStand, meter, tegelRegels, tegelWaarde, zin } from "../dist/stand.js";
import { foutcode, leesFormulier } from "../dist/audi.js";

const vb = (n) => JSON.parse(readFileSync(new URL(`./fixtures/${n}.json`, import.meta.url), "utf8"));
const NU = Date.parse("2026-11-23T10:00:00Z");

test("elektrisch: accu, bereik, laden, slot", () => {
  const s = leesStand(vb("etron"), NU);
  assert.equal(s.soort, "electric");
  assert.equal(s.accu, 69);
  assert.equal(s.bereikKm, 300);
  assert.equal(s.km, 43740);
  assert.equal(s.opSlot, true);
  assert.deepEqual(s.ramenOpen, []);
  assert.equal(s.tijd, Date.parse("2026-11-23T08:09:17Z"));
  assert.equal(laadTekst(s), "laadt met 11 kW, vol over 1 uur 35 min, tot 80%");
  assert.equal(tegelWaarde(s), "69% · 300 km");
  assert.equal(meter(s), 69);
  assert.match(zin(s), /^accu 69% \(ongeveer 300 km\), op slot, deuren en ramen dicht, laadt met 11 kW/);
  assert.match(zin(s), /kilometerstand 43\.740 km$/);
  const r = tegelRegels(s, NU);
  assert.ok(r.length <= 6 && r.every((x) => x.length <= 120));
  assert.equal(r.at(-1), "Stand van 09:09");
});

test("benzine: tank, niet op slot, raam open, geen laadtekst", () => {
  const s = leesStand(vb("benzine"), NU);
  assert.equal(s.brandstof, 63);
  assert.equal(s.accu, undefined);
  assert.equal(s.opSlot, false);
  assert.deepEqual(s.ramenOpen, ["linksvoor"]);
  assert.equal(tegelWaarde(s), "63% · 412 km");
  assert.equal(zin(s), "tank 63% (ongeveer 412 km), niet op slot, open: raam linksvoor, kilometerstand 128.455 km");
});

test("plug-in hybride: tank en accu, niet aan de lader", () => {
  const s = leesStand(vb("phev"), NU);
  assert.equal(s.soort, "hybrid");
  assert.equal(s.brandstof, 55);
  assert.equal(s.accu, 92);
  assert.equal(meter(s), 55);
  assert.equal(laadTekst(s), "niet aan de lader");
  assert.match(zin(s), /^tank 55% \(520 km\), accu 92% \(48 km elektrisch\), samen ongeveer 568 km, op slot/);
  assert.equal(tegelWaarde(s), "55% · 568 km");   // 12 tekens: past nog
});

test("alleen fouten van CARIAD: AlleenFouten (de vorige stand blijft staan)", () => {
  assert.throws(() => leesStand(vb("fouten"), NU), AlleenFouten);
});

test("parkeerplek en auto's", () => {
  assert.deepEqual(leesPlek(vb("parkeerplek")), { lat: 52.090736, lon: 5.12142, tijd: Date.parse("2026-11-23T08:09:17Z") });
  assert.equal(leesPlek({}), null);
  assert.deepEqual(leesAutos(vb("autos")), [{ vin: "WAUZZZGE0PB000001", naam: "Q8 e-tron" }]);
});

test("inlogpagina van Auth0: formulier en foutcode", () => {
  const html = `<form class="x" data-form-primary="true" method="POST"><input type="hidden" name="state" value="abc&amp;d"/>
    <input id="username" name="username" value=""/><input id="password" type="password" name="password"/></form>`;
  assert.deepEqual(leesFormulier(html), { velden: { state: "abc&d" }, wachtwoord: true, actie: undefined });
  assert.equal(foutcode('<span id="error-element-username" data-error-code="wrong-email-credentials">'), "wrong-email-credentials");
});
