// Tests voor bouwWinkel met bronnen die niet te vertrouwen zijn (audit 2026-12-07, H-1): een id of bestandspad uit een
// bron mag nooit iets buiten de winkel wissen of overschrijven, en nooit een bestand van buiten de bron de winkel in halen.
// Draaien: npm test (node --test).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, readlinkSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import YAML from "yaml";
import { SCHEMA_ID, binnen, bouwWinkel } from "../cli/accessoire.mjs";

const SCHEMA = JSON.parse(readFileSync(new URL("../schema/app.schema.json", import.meta.url), "utf8"));

/** Een zandbak met een winkel, een bron (map, alleen met --dev) en een map 'buiten' die niet mag veranderen. */
function zandbak(manifest, maakBron = () => {}) {
  const z = mkdtempSync(join(tmpdir(), "openbolle-test-"));
  const winkel = join(z, "winkel"), bron = join(z, "bron"), buiten = join(z, "buiten");
  for (const d of [winkel, bron, buiten]) mkdirSync(d);
  writeFileSync(join(buiten, "geheim.txt"), "niet aankomen\n");
  writeFileSync(join(buiten, "logo.png"), "png van buiten");
  writeFileSync(join(winkel, "winkel.yaml"), YAML.stringify({ naam: "proef", bronnen: [{ pad: bron }] }));
  writeFileSync(join(bron, "app.yaml"), YAML.stringify({ manifest: 1, naam: "Proef", versie: "1.0.0", ...manifest }));
  (maakBron ?? (() => {}))({ z, winkel, bron, buiten });
  return { z, winkel, bron, buiten };
}

/** Alles onder `d` (ook links, zonder ze te volgen) met de inhoud als hash. */
function foto(d, uit = new Map(), pre = "") {
  for (const n of readdirSync(d).sort()) {
    const p = join(d, n), st = lstatSync(p), k = pre + n;
    if (st.isSymbolicLink()) uit.set(k, "link:" + readlinkSync(p));
    else if (st.isDirectory()) { uit.set(k, "map"); foto(p, uit, k + "/"); }
    else uit.set(k, createHash("sha256").update(readFileSync(p)).digest("hex"));
  }
  return uit;
}

/** bouwWinkel moet weigeren, en in de hele zandbak (winkel, bron en buiten) mag niets veranderd zijn. */
function moetWeigeren(manifest, maakBron, melding) {
  const zb = zandbak(manifest, maakBron);
  try {
    const voor = foto(zb.z);
    assert.throws(() => bouwWinkel(zb.winkel, { dev: true }), melding);
    assert.deepEqual(foto(zb.z), voor, "er is iets in de zandbak veranderd");
    assert.ok(existsSync(join(zb.buiten, "geheim.txt")));
    assert.equal(readFileSync(join(zb.buiten, "geheim.txt"), "utf8"), "niet aankomen\n");
  } finally { rmSync(zb.z, { recursive: true, force: true }); }
}

const logo = ({ bron }) => writeFileSync(join(bron, "logo.png"), "png");

test("SCHEMA_ID is dezelfde regel als properties.id.pattern in het schema", () => {
  assert.equal(SCHEMA.properties.id.pattern, SCHEMA_ID.source.replace(/\$$/, "(?![\\s\\S])"));
});

test("een gewone bron komt in de winkel", () => {
  const zb = zandbak({ id: "goede-app", logo: "logo.png", presentatie: { documentatie: "docs/handleiding.md", afbeeldingen: [{ bestand: "afbeeldingen/scherm.png", uitleg: "Scherm" }] } }, ({ bron }) => {
    writeFileSync(join(bron, "logo.png"), "png");
    mkdirSync(join(bron, "docs")); writeFileSync(join(bron, "docs", "handleiding.md"), "# Hallo\n");
    mkdirSync(join(bron, "afbeeldingen")); writeFileSync(join(bron, "afbeeldingen", "scherm.png"), "scherm");
  });
  try {
    const buitenVoor = foto(zb.buiten);
    const r = bouwWinkel(zb.winkel, { dev: true });
    assert.equal(r.winkel.plugins.length, 1);
    const e = r.winkel.plugins[0];
    assert.equal(e.id, "goede-app");
    assert.equal(e.logo, "apps/goede-app/logo.png");
    assert.equal(e.documentatie, "apps/goede-app/docs/handleiding.md");
    assert.equal(e.afbeeldingen[0].bestand, "apps/goede-app/afbeeldingen/scherm.png");
    for (const f of ["app.yaml", "logo.png", "docs/handleiding.md", "afbeeldingen/scherm.png"]) assert.ok(existsSync(join(zb.winkel, "apps", "goede-app", f)), f);
    assert.deepEqual(foto(zb.buiten), buitenVoor);
  } finally { rmSync(zb.z, { recursive: true, force: true }); }
});

test("id met '..' (zou een map buiten de winkel wissen)", () => moetWeigeren({ id: "../../buiten" }, logo, /id/));
test("id '../x'", () => moetWeigeren({ id: "../x" }, logo, /id/));
test("id met hoofdletters of een slash", () => moetWeigeren({ id: "Goed/../../x" }, logo, /id/));
test("id ontbreekt", () => moetWeigeren({}, logo, /id/));

test("logo buiten de bron (..)", () => moetWeigeren({ id: "app-een", logo: "../buiten/logo.png" }, null, /'\.\.'/));
test("logo als absoluut pad", () => {
  const z = mkdtempSync(join(tmpdir(), "openbolle-pad-"));
  try { moetWeigeren({ id: "app-een", logo: join(z, "logo.png") }, null, /absoluut/); } finally { rmSync(z, { recursive: true, force: true }); }
});
test("logo met backslashes", () => moetWeigeren({ id: "app-een", logo: "..\\buiten\\logo.png" }, null, /backslash/));
test("logo met NUL-teken", () => moetWeigeren({ id: "app-een", logo: "logo.png\0.txt" }, logo, /NUL/));
test("afbeelding buiten de bron", () => moetWeigeren({ id: "app-een", presentatie: { afbeeldingen: [{ bestand: "../../buiten/logo.png", uitleg: "x" }] } }, null, /'\.\.'/));
test("documentatie buiten de bron", () => moetWeigeren({ id: "app-een", presentatie: { documentatie: "docs/../../buiten/geheim.txt" } }, null, /'\.\.'/));
test("profiel van een accessoire-app buiten de bron", () =>
  moetWeigeren({ id: "acc_een", soort: "accessoire", profiel: "../buiten/geheim.txt", handtekening: "dist/p.sig" }, ({ bron }) => {
    mkdirSync(join(bron, "dist")); writeFileSync(join(bron, "dist", "p.sig"), "sig");
  }, /'\.\.'/));
test("handtekening van een accessoire-app buiten de bron", () =>
  moetWeigeren({ id: "acc_een", soort: "accessoire", profiel: "dist/p.json", handtekening: "../../buiten/geheim.txt" }, ({ bron }) => {
    mkdirSync(join(bron, "dist")); writeFileSync(join(bron, "dist", "p.json"), "{}");
  }, /'\.\.'/));

test("logo als symbolische link naar buiten", () =>
  moetWeigeren({ id: "app-een", logo: "logo.png" }, ({ bron, buiten }) => symlinkSync(join(buiten, "logo.png"), join(bron, "logo.png")), /symbolische link/));
test("map met afbeeldingen als symbolische link naar buiten", () =>
  moetWeigeren({ id: "app-een", presentatie: { afbeeldingen: [{ bestand: "afbeeldingen/logo.png", uitleg: "x" }] } },
    ({ bron, buiten }) => symlinkSync(buiten, join(bron, "afbeeldingen")), /symbolische link/));
test("manifest als symbolische link naar buiten", () =>
  moetWeigeren({ id: "app-een" }, ({ bron, buiten }) => {
    writeFileSync(join(buiten, "app.yaml"), readFileSync(join(bron, "app.yaml")));
    rmSync(join(bron, "app.yaml")); symlinkSync(join(buiten, "app.yaml"), join(bron, "app.yaml"));
  }, /symbolische link/));

test("binnen(): goede en foute paden", () => {
  const w = mkdtempSync(join(tmpdir(), "openbolle-binnen-"));
  try {
    assert.equal(binnen(w, "a/b.png"), join(w, "a", "b.png"));
    for (const f of ["../x", "a/../../x", "/etc/passwd", "a\\b", "a\0b", "", "..", "a/..", null, 3]) assert.throws(() => binnen(w, f), undefined, String(f));
  } finally { rmSync(w, { recursive: true, force: true }); }
});

test("schema: paden van afbeeldingen en documentatie blijven in de map van de app", () => {
  const pr = SCHEMA.properties.presentatie.properties;
  const png = new RegExp(pr.afbeeldingen.items.properties.bestand.pattern, "u"), md = new RegExp(pr.documentatie.pattern, "u");
  for (const g of ["scherm.png", "afbeeldingen/scherm.png", "a.b/c-d_e.png"]) assert.ok(png.test(g), g);
  for (const f of ["../x.png", "a/../x.png", "/x.png", ".x.png", "a/.x.png", "a//x.png", "a\\x.png"]) assert.ok(!png.test(f), f);
  for (const g of ["handleiding.md", "docs/handleiding.md"]) assert.ok(md.test(g), g);
  for (const f of ["../x.md", "docs/../../x.md", "/x.md", ".git/x.md", "a\\x.md"]) assert.ok(!md.test(f), f);
});
