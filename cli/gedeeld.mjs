// Gedeeld door nieuw, dev en controleer: paden, manifest lezen, vrije poort, app starten.
import { spawn } from "node:child_process";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { createServer } from "node:net";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import YAML from "yaml";

/** Hoofdmap van dit pakket (waar schema/, sjabloon/ en tools/ staan). */
export const PAKKET = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const AANROEP = "npx github:jolynstudios/openbolle-apps";

/** De namen die BolleOS kent (iconen, kleuren, geluiden), voor een melding van een app. */
export function leesNamen() {
  return JSON.parse(readFileSync(join(PAKKET, "schema", "bolleos.json"), "utf8"));
}

/**
 * Alles wat er aan een melding mis is, zoals melding_van() in de broker het bekijkt (recht meldingen:sturen, namen van
 * BolleOS). Leeg = goed. De broker laat een melding met één fout helemaal vallen; het antwoord of blok zelf blijft.
 */
export function meldingProblemen(x, rechten, namen = leesNamen()) {
  const p = [];
  if (!rechten.has("meldingen:sturen")) p.push("de app heeft het recht meldingen:sturen niet");
  if (!x || typeof x !== "object" || Array.isArray(x)) return [...p, "melding moet een object zijn"];
  const { titel, icoon, kleur, geluid } = x;
  if (typeof titel !== "string" || !titel.trim() || Buffer.byteLength(titel.trim()) > 27 || /[\u0000-\u001f]/.test(titel)) {
    p.push("titel ontbreekt of is te lang (hooguit 27 bytes, ongeveer 24 tekens)");
  }
  if (!namen.iconen.includes(icoon)) p.push(`onbekend icoon: ${icoon}`);
  if (kleur != null && !(typeof kleur === "string" && (namen.kleuren.includes(kleur) || /^#[0-9A-Fa-f]{6}$/.test(kleur)))) {
    p.push(`onbekende kleur: ${kleur}`);
  }
  if (geluid != null && !namen.geluiden.includes(geluid)) p.push(`onbekend geluid: ${geluid}`);
  return p;
}

/**
 * Kijkt een melding na zoals de broker dat doet (recht meldingen:sturen, namen van BolleOS).
 * Geeft { melding } terug als hij goed is, anders { reden } (de eerste fout).
 */
export function controleerMelding(x, rechten, namen = leesNamen()) {
  const p = meldingProblemen(x, rechten, namen);
  if (p.length) return { reden: p[0] };
  const { titel, icoon, kleur, geluid } = x;
  return { melding: { titel: titel.trim(), icoon, ...(kleur ? { kleur } : {}), ...(geluid ? { geluid } : {}) } };
}

/** Lengte in tekens (code points), zoals Python len() telt. */
const tekens = (s) => Array.from(String(s ?? "")).length;

/**
 * Wat er aan het ruwe blok van een app (het antwoord op POST /blok/<id>) beter kan, gemeten aan het scherm van Bolle
 * (BolleOS 1.1.7: logo, titel klein, waarde groot, meter als ring, 3 regels; zonder waarde en meter een lijst van 5) en
 * aan de broker (blok_van). Voor `dev` (notities) en `controleer --contract` (let op). Leeg = niets op aan te merken.
 */
export function blokProblemen(j, rechten, namen = leesNamen()) {
  if (!j || typeof j !== "object" || Array.isArray(j)) return ["het antwoord is geen blok (een JSON-object met titel, waarde, regels)"];
  const p = [];
  if (j.regels !== undefined && !Array.isArray(j.regels)) p.push("regels moet een lijst zijn.");
  const regels = Array.isArray(j.regels) ? j.regels.map(String) : [];
  if (j.titel && tekens(j.titel) > 16) p.push(`titel is ${tekens(j.titel)} tekens; op het scherm passen er 16 (de broker kapt af bij 24).`);
  const waarde = String(j.waarde ?? "");
  if (tekens(waarde) > 10) p.push(`waarde is ${tekens(waarde)} tekens; groot in het midden past ca. 10 (daarna kleiner, de broker kapt af bij 24).`);
  const meterGoed = typeof j.meter === "number" && Number.isFinite(j.meter) && j.meter >= 0 && j.meter <= 100;
  if (j.meter !== undefined && j.meter !== null && !meterGoed) p.push(`meter moet een getal van 0 tot 100 zijn; de broker laat ${JSON.stringify(j.meter)} weg.`);
  const lijst = !waarde && !meterGoed, max = lijst ? 5 : 3;
  if (regels.length > max) {
    p.push(lijst ? `${regels.length} regels; een lijst (geen waarde en geen meter) toont er 5.`
      : `${regels.length} regels bij een waarde of meter; Bolle toont er 3 (de assistent leest er 6).`);
  }
  if (regels.length > 6) p.push(`${regels.length} regels; de broker geeft er 6 door.`);
  const lang = regels.filter((r) => tekens(r) > 120).length;
  if (lang) p.push(`${lang} regel${lang > 1 ? "s zijn" : " is"} langer dan 120 tekens; de broker kapt af (op het scherm: één regel, te lang = puntjes).`);
  if (!waarde && !meterGoed && !regels.length) p.push("geen waarde, meter of regels: Bolle toont \"Deze app laat hier niets zien\".");
  if (j.melding !== undefined && j.melding !== null) {
    for (const x of meldingProblemen(j.melding, rechten, namen)) p.push(`melding: ${x}; de broker laat de melding vallen.`);
    if (j.melding && typeof j.melding === "object" && j.melding.id !== undefined && String(j.melding.id) === "") {
      p.push("melding: id is leeg; dan stuurt de broker hem nooit. Laat id weg of geef een waarde.");
    }
  }
  return p;
}

export function leesSchema() {
  return JSON.parse(readFileSync(join(PAKKET, "schema", "app.schema.json"), "utf8"));
}

/**
 * De naam van het manifest van een app, en de namen die we ook lezen (de eerste die bestaat telt). plugin.yaml is de
 * oude naam: die lezen we nog, zodat bestaande apps en winkels blijven werken.
 */
export const MANIFEST = "app.yaml";
export const MANIFEST_NAMEN = ["app.yaml", "plugin.yaml"];

/** De mappen met apps in een repo of winkel: apps/<id>/ en (de oude naam) plugins/<id>/. */
export const APP_MAPPEN = ["apps", "plugins"];

/** De bestandsnaam van het manifest in `map` (de eerste uit MANIFEST_NAMEN die bestaat), of MANIFEST als er geen is. */
export function manifestNaam(map) {
  return MANIFEST_NAMEN.find((n) => existsSync(join(map, n))) ?? MANIFEST;
}

/** Staat er een manifest in `map`? */
export const heeftManifest = (map) => MANIFEST_NAMEN.some((n) => existsSync(join(map, n)));

/** Alle mappen in apps/ en plugins/ onder `root` (gesorteerd per map), met of zonder manifest. */
export function appMappen(root) {
  const uit = [];
  for (const a of APP_MAPPEN) {
    const d = join(root, a);
    if (!existsSync(d) || !statSync(d).isDirectory()) continue;
    for (const n of readdirSync(d).sort()) if (statSync(join(d, n)).isDirectory()) uit.push(join(d, n));
  }
  return uit;
}

/** Heeft `root` een map apps/ of plugins/? */
export const heeftAppMap = (root) => APP_MAPPEN.some((a) => existsSync(join(root, a)));

/** Leest het manifest (app.yaml, of het oude plugin.yaml) in een map. Gooit een Error met een Nederlandse melding. */
export function leesManifest(map) {
  const naam = manifestNaam(map), pad = join(map, naam);
  if (!existsSync(pad)) throw new Error(`geen ${MANIFEST} in ${map}`);
  const doc = YAML.parseDocument(readFileSync(pad, "utf8"), { prettyErrors: true });
  if (doc.errors.length) throw new Error(`${naam} is geen geldige YAML: ${doc.errors[0].message.split("\n")[0]}`);
  return doc.toJS();
}

/** Een vrije TCP-poort op 127.0.0.1 (of de gevraagde, als die vrij is). */
export function vrijePoort(liefst = 0) {
  return new Promise((klaar, mislukt) => {
    const s = createServer();
    s.unref();
    s.once("error", (e) => (liefst ? vrijePoort(0).then(klaar, mislukt) : mislukt(e)));
    s.listen(liefst, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => klaar(port));
    });
  });
}

export const wacht = (ms) => new Promise((r) => setTimeout(r, ms));

/** Wacht tot GET /gezond 200 geeft. Geeft false bij timeout of als `nogBezig()` false wordt. */
export async function wachtOpGezond(poort, timeoutMs, nogBezig = () => true) {
  const eind = Date.now() + timeoutMs;
  while (Date.now() < eind && nogBezig()) {
    try {
      const r = await fetch(`http://127.0.0.1:${poort}/gezond`, { signal: AbortSignal.timeout(1000) });
      if (r.ok) return true;
    } catch { /* nog niet */ }
    await wacht(300);
  }
  return false;
}

/** POST JSON naar de app en geef de JSON terug. */
export async function postJson(url, obj, timeoutMs = 10_000) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(obj),
    signal: AbortSignal.timeout(timeoutMs),
  });
  const tekst = await r.text();
  let json;
  try { json = JSON.parse(tekst); } catch { throw new Error(`antwoord is geen JSON (HTTP ${r.status}): ${tekst.slice(0, 200)}`); }
  return { status: r.status, json };
}

function heeftPython() {
  return new Promise((klaar) => {
    const p = spawn("python3", ["--version"], { stdio: "ignore" });
    p.on("error", () => klaar(false));
    p.on("exit", (c) => klaar(c === 0));
  });
}

function draai(cmd, args, opties) {
  return new Promise((klaar, mislukt) => {
    const p = spawn(cmd, args, opties);
    p.on("error", mislukt);
    p.on("exit", (c) => (c === 0 ? klaar() : mislukt(new Error(`${cmd} ${args.join(" ")} stopte met code ${c}`))));
  });
}

/**
 * Start de app in `map` lokaal (zonder Docker) op `poort`. Geeft het kindproces terug (eigen procesgroep, zodat
 * stop() ook npm en tsc/node eronder stopt). `uitvoer`: "erven" (naar de terminal) of "stil".
 */
export async function startApp(map, manifest, { poort, brokerUrl, uitvoer = "erven", log = console.log } = {}) {
  const taal = manifest?.runtime?.taal;
  const env = { ...process.env, POORT: String(poort), PYTHONUNBUFFERED: "1", PYTHONDONTWRITEBYTECODE: "1" };
  if (brokerUrl) env.BROKER_URL = brokerUrl;
  const stdio = uitvoer === "stil" ? "ignore" : "inherit";
  let cmd, args;
  if (taal === "python") {
    if (!existsSync(join(map, "plugin.py"))) throw new Error("runtime.taal is python, maar plugin.py ontbreekt");
    if (!(await heeftPython())) throw new Error("python3 niet gevonden; installeer Python 3 om deze app te draaien");
    cmd = "python3"; args = ["plugin.py"];
  } else if (taal === "node") {
    const pj = join(map, "package.json");
    if (!existsSync(pj)) throw new Error("runtime.taal is node, maar package.json ontbreekt");
    const scripts = JSON.parse(readFileSync(pj, "utf8")).scripts ?? {};
    if (!existsSync(join(map, "node_modules"))) {
      log("node_modules ontbreekt: npm install ...");
      await draai("npm", ["install", "--no-audit", "--no-fund"], { cwd: map, stdio: uitvoer === "stil" ? "ignore" : "inherit" });
    }
    const script = scripts.dev ? "dev" : scripts.start ? "start" : null;
    if (!script) throw new Error("package.json heeft geen script dev of start");
    cmd = "npm"; args = ["run", "--silent", script];
  } else {
    throw new Error(`runtime.taal '${taal}' kan ik niet lokaal starten (alleen python en node)`);
  }
  const kind = spawn(cmd, args, { cwd: map, env, stdio, detached: true });
  kind.on("error", () => {});
  kind.stop = () => stopGroep(kind);
  return kind;
}

/** Stopt een kindproces met alles eronder (SIGTERM, na 2 s SIGKILL). */
export function stopGroep(kind) {
  return new Promise((klaar) => {
    if (!kind || kind.exitCode !== null || kind.signalCode !== null) return klaar();
    const t = setTimeout(() => { try { process.kill(-kind.pid, "SIGKILL"); } catch { /* al weg */ } klaar(); }, 2000);
    kind.once("exit", () => { clearTimeout(t); try { process.kill(-kind.pid, "SIGKILL"); } catch { /* al weg */ } klaar(); });
    try { process.kill(-kind.pid, "SIGTERM"); } catch { clearTimeout(t); klaar(); }
  });
}
