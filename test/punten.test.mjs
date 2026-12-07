// Plekken op de kaart: het vak dat een app te zien krijgt, en wat er van zijn antwoord overblijft (cli/punten.mjs).
// Draaien: npm test (node --test).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import Ajv2020 from "ajv/dist/2020.js";
import YAML from "yaml";
import { puntenManifestFouten, puntenVerzoek, puntenZeef } from "../cli/punten.mjs";
import { foutenVoor } from "../cli/controleer.mjs";

const SCHEMA = JSON.parse(readFileSync(new URL("../schema/app.schema.json", import.meta.url), "utf8"));
const M = YAML.parse(readFileSync(new URL("../apps/voorbeeld-punten/app.yaml", import.meta.url), "utf8"));
const geldig = new Ajv2020({ strict: false, validateFormats: false }).compile(SCHEMA);
const VRAAG = puntenVerzoek(52.0907, 5.1214);
const punt = (over = {}) => ({ id: "a1", lat: 52.0907, lon: 5.1214, soort: "controle", titel: "Controle", geldig_s: 1800, ...over });

test("het verzoek is alleen het vak en het gebied eromheen", () => {
  assert.deepEqual(VRAAG, { vak: { lat: 52.05, lon: 5.1, graden: 0.05 }, gebied: { zuid: 52, west: 5.05, noord: 52.15, oost: 5.2 } });
  assert.deepEqual(puntenVerzoek(52.099999, 5.149999), VRAAG);          // iedereen in het vak geeft hetzelfde verzoek
  assert.notDeepEqual(puntenVerzoek(52.1, 5.1214), VRAAG);
});

test("het voorbeeld past in het schema en bij de regels", () => {
  assert.equal(geldig(M), true, JSON.stringify(geldig.errors));
  assert.deepEqual(puntenManifestFouten(M), []);
  assert.deepEqual(foutenVoor(new URL("../apps/voorbeeld-punten", import.meta.url).pathname), []);
});

test("regels van het manifest", () => {
  const fout = (over) => { const m = { ...M, ...over }; for (const k of Object.keys(m)) if (m[k] === undefined) delete m[k]; return [geldig(m), puntenManifestFouten(m)]; };
  assert.deepEqual(fout({ rechten: ["kaart:waarschuwen"] }), [false, ["recht kaart:waarschuwen kan niet zonder kaart:punten", "punten zonder recht kaart:punten"]]);
  assert.deepEqual(fout({ rechten: [] }), [false, ["punten zonder recht kaart:punten"]]);
  assert.deepEqual(fout({ punten: undefined }), [false, ["recht kaart:punten zonder blok punten", "recht kaart:waarschuwen zonder soort die kan waarschuwen (controle, gevaar, afsluiting)"]]);
  assert.equal(fout({ punten: { soorten: ["parkeren", "plek"] } })[0], false);
  assert.deepEqual(fout({ rechten: ["kaart:punten"], punten: { soorten: ["parkeren"] } }), [true, []]);
  for (const punten of [{}, { soorten: [] }, { soorten: ["ernstig"] }, { soorten: ["controle"], kleur: "rood" }, { soorten: ["controle"], verversen_s: 30 }]) {
    assert.equal(fout({ punten })[0], false, JSON.stringify(punten));
  }
});

test("een fout punt valt weg, de rest blijft", () => {
  const z = puntenZeef(M, { punten: [punt(), null, punt({ id: "a1" }), punt({ id: "b:12" }), punt({ id: "x", soort: "ernstig" }), punt({ id: "ver", lat: 53.2 }),
    punt({ id: "tekst", lat: "52.09" }), punt({ id: "eeuwig", geldig_s: 0 }), punt({ id: "zonder", geldig_s: undefined }), punt({ id: "goed", soort: "plek" })] }, VRAAG);
  assert.deepEqual(z.goed.map((p) => p.id), ["a1", "goed"]);
  assert.equal(z.weg.length, 8);
  assert.match(z.weg.join("\n"), /ligt buiten het gevraagde gebied/);
  assert.deepEqual(puntenZeef(M, [1, 2], VRAAG).goed, []);
  assert.equal(puntenZeef(M, { punten: "veel" }, VRAAG).weg.length, 1);
});

test("alleen soorten uit het manifest, hooguit vijftig, en geen eigen kleur", () => {
  const m = { ...M, punten: { soorten: ["plek"] } };
  assert.match(puntenZeef(m, { punten: [punt()] }, VRAAG).weg[0], /staat niet in punten.soorten/);
  const veel = puntenZeef(M, { punten: Array.from({ length: 60 }, (_, n) => punt({ id: `p${n}` })) }, VRAAG);
  assert.deepEqual([veel.goed.length, veel.weg.length], [50, 10]);
  const z = puntenZeef(M, { punten: [punt({ kleur: "rood", ernstig: true, titel: "T".repeat(30), geldig_s: 999999 })] }, VRAAG);
  assert.equal(z.goed.length, 1);
  assert.deepEqual(z.letOp, ["a1: geldig_s wordt 86400 (hooguit een etmaal)", "a1: titel wordt afgekapt op 20 tekens", "a1: ernstig, kleur wordt genegeerd (kleur, icoon en geluid bepaalt openBolle)"]);
});
