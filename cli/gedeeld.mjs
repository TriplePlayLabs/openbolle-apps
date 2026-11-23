// Gedeeld door nieuw, dev en controleer: paden, manifest lezen, vrije poort, plugin starten.
import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { createServer } from "node:net";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import YAML from "yaml";

/** Hoofdmap van dit pakket (waar schema/, sjabloon/ en tools/ staan). */
export const PAKKET = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const AANROEP = "npx github:jolynstudios/openbolle-plugins";

/** De namen die BolleOS kent (iconen, kleuren, geluiden), voor een melding van een plugin. */
export function leesNamen() {
  return JSON.parse(readFileSync(join(PAKKET, "schema", "bolleos.json"), "utf8"));
}

/**
 * Kijkt een melding na zoals de broker dat doet (recht meldingen:sturen, namen van BolleOS).
 * Geeft { melding } terug als hij goed is, anders { reden }.
 */
export function controleerMelding(x, rechten, namen = leesNamen()) {
  if (!rechten.has("meldingen:sturen")) return { reden: "de plugin heeft het recht meldingen:sturen niet" };
  if (!x || typeof x !== "object" || Array.isArray(x)) return { reden: "melding moet een object zijn" };
  const { titel, icoon, kleur, geluid } = x;
  if (typeof titel !== "string" || !titel.trim() || Buffer.byteLength(titel.trim()) > 27 || /[\u0000-\u001f]/.test(titel)) {
    return { reden: "titel ontbreekt of is te lang (hooguit 27 bytes, ongeveer 24 tekens)" };
  }
  if (!namen.iconen.includes(icoon)) return { reden: `onbekend icoon: ${icoon}` };
  if (kleur != null && !(typeof kleur === "string" && (namen.kleuren.includes(kleur) || /^#[0-9A-Fa-f]{6}$/.test(kleur)))) {
    return { reden: `onbekende kleur: ${kleur}` };
  }
  if (geluid != null && !namen.geluiden.includes(geluid)) return { reden: `onbekend geluid: ${geluid}` };
  return { melding: { titel: titel.trim(), icoon, ...(kleur ? { kleur } : {}), ...(geluid ? { geluid } : {}) } };
}

export function leesSchema() {
  return JSON.parse(readFileSync(join(PAKKET, "schema", "plugin.schema.json"), "utf8"));
}

/** Leest plugin.yaml in een map. Gooit een Error met een Nederlandse melding. */
export function leesManifest(map) {
  const pad = join(map, "plugin.yaml");
  if (!existsSync(pad)) throw new Error(`geen plugin.yaml in ${map}`);
  const doc = YAML.parseDocument(readFileSync(pad, "utf8"), { prettyErrors: true });
  if (doc.errors.length) throw new Error(`plugin.yaml is geen geldige YAML: ${doc.errors[0].message.split("\n")[0]}`);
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

/** POST JSON naar de plugin en geef de JSON terug. */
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
 * Start de plugin in `map` lokaal (zonder Docker) op `poort`. Geeft het kindproces terug (eigen procesgroep, zodat
 * stop() ook npm en tsc/node eronder stopt). `uitvoer`: "erven" (naar de terminal) of "stil".
 */
export async function startPlugin(map, manifest, { poort, brokerUrl, uitvoer = "erven", log = console.log } = {}) {
  const taal = manifest?.runtime?.taal;
  const env = { ...process.env, POORT: String(poort), PYTHONUNBUFFERED: "1", PYTHONDONTWRITEBYTECODE: "1" };
  if (brokerUrl) env.BROKER_URL = brokerUrl;
  const stdio = uitvoer === "stil" ? "ignore" : "inherit";
  let cmd, args;
  if (taal === "python") {
    if (!existsSync(join(map, "plugin.py"))) throw new Error("runtime.taal is python, maar plugin.py ontbreekt");
    if (!(await heeftPython())) throw new Error("python3 niet gevonden; installeer Python 3 om deze plugin te draaien");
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
