// Slim peilen (src/peilen.ts) en de echte app tegen een nagemaakte broker en een nagemaakte Tesla (geen internet):
// hoeveel aanvragen gaan er echt naar Tesla, wordt een slapende auto nooit gewekt en wacht hij na een 429.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { spawn } from "node:child_process";
import { PEIL, magKijken, verversS, wachtMs } from "../dist/peilen.js";

const MIN = 60_000;

test("rijden of laden: vaak; wakker geparkeerd: met rust laten; slapend: steeds langer", () => {
  assert.equal(verversS({ tijd: 0, slaapt: false, rijdt: true }), PEIL.actiefS);
  assert.equal(verversS({ tijd: 0, slaapt: false, laden: "Charging" }), PEIL.ladenS);
  assert.equal(PEIL.ladenS, 60);                                     // laden: elke minuut (Genoeg geladen in de app)
  assert.equal(verversS({ tijd: 0, slaapt: false, laden: "Complete" }), PEIL.wakkerS);
  assert.equal(verversS({ tijd: 0, slaapt: true, slaapReeks: 1 }), 20 * 60);
  assert.equal(verversS({ tijd: 0, slaapt: true, slaapReeks: 2 }), 40 * 60);
  assert.equal(verversS({ tijd: 0, slaapt: true, slaapReeks: 9 }), 60 * 60);
});

test("budget bijna op: rustiger aan", () => {
  const s = { tijd: 0, slaapt: false, rijdt: true };
  assert.equal(verversS(s, 0.75), 2 * PEIL.actiefS);
  assert.equal(verversS(s, 0.95), 4 * PEIL.actiefS);
});

test("magKijken: cache, verzoek van de gebruiker en Retry-After", () => {
  const nu = 10 * 60 * MIN;
  const s = { tijd: nu - 4 * MIN, gekeken: nu - 4 * MIN, slaapt: false, rijdt: true };
  assert.equal(magKijken(null, nu), true);
  assert.equal(magKijken(s, nu), false);                       // 4 min oud, rijdend: nog goed
  assert.equal(magKijken({ ...s, gekeken: nu - 6 * MIN }, nu), true);
  assert.equal(magKijken(s, nu, { vers: true }), true);        // Ververs: wel
  assert.equal(magKijken({ ...s, wachtTot: nu + MIN }, nu, { vers: true }), false);   // Tesla zei wachten: ook niet
});

test("Retry-After lezen, begrensd", () => {
  assert.equal(wachtMs("120"), 120_000);
  assert.equal(wachtMs("5"), 60_000);
  assert.equal(wachtMs("99999"), 3_600_000);
  assert.equal(wachtMs(null), 300_000);
  assert.equal(wachtMs(new Date(Date.now() + 600_000).toUTCString()) > 500_000, true);
});

// ---------------------------------------------------------------- de echte app

function luister(behandel) {
  return new Promise((ok) => {
    const s = createServer(behandel);
    s.listen(0, "127.0.0.1", () => ok(s));
  });
}

async function opzet(t) {
  const tesla = { online: true, telling: {}, antwoord429: false, vertraging: 0 };
  const opslag = new Map();
  const broker = await luister((req, res) => {
    let body = "";
    req.on("data", (c) => (body += c));
    req.on("end", () => {
      if (req.url === "/plugin/v1/oauth/token") { res.end(JSON.stringify({ access_token: "test-token", verloopt_over: 3000 })); return; }
      const k = decodeURIComponent((req.url ?? "").replace("/plugin/v1/opslag/", ""));
      if (req.method === "PUT") { opslag.set(k, body); res.end("{}"); return; }
      if (opslag.has(k)) res.end(opslag.get(k)); else { res.statusCode = 404; res.end("{}"); }
    });
  });
  const api = await luister((req, res) => {
    const pad = (req.url ?? "").split("?")[0];
    tesla.telling[pad] = (tesla.telling[pad] ?? 0) + 1;
    assert.equal(req.headers.authorization, "Bearer test-token");
    if (tesla.antwoord429) { res.statusCode = 429; res.setHeader("Retry-After", "600"); res.end("{}"); return; }
    if (pad === "/api/1/vehicles") {
      res.end(JSON.stringify({ response: [{ vin: "VIN123", display_name: "Rood", state: tesla.online ? "online" : "asleep" }] }));
      return;
    }
    if (pad.endsWith("/wake_up")) { res.end(JSON.stringify({ response: { state: "waking" } })); return; }
    if (!tesla.online) { res.statusCode = 408; res.end("{}"); return; }
    setTimeout(() => res.end(JSON.stringify({ response: {
      display_name: "Rood",
      charge_state: { battery_level: 64, battery_range: 200, charging_state: "Charging", charger_power: 11,
        minutes_to_full_charge: 95, charge_limit_soc: 80 },
      climate_state: { outside_temp: 7.5, inside_temp: 18 },
      drive_state: { shift_state: null, latitude: 52.1, longitude: 5.1 },
      vehicle_state: { odometer: 10000, locked: true },
      vehicle_config: { car_type: "modely" },
    } })), tesla.vertraging);
  });
  const poort = 18000 + Math.floor(Math.random() * 2000);
  const app = spawn(process.execPath, ["dist/plugin.js"], {
    env: { ...process.env, POORT: String(poort), BROKER_URL: `http://127.0.0.1:${broker.address().port}`,
      TESLA_API: `http://127.0.0.1:${api.address().port}`, TESLA_BUDGET_MS: "1000" },
    stdio: "ignore",
  });
  t.after(() => { app.kill(); broker.close(); api.close(); });
  for (let i = 0; i < 50; i++) {                          // wacht tot de app luistert
    try { await fetch(`http://127.0.0.1:${poort}/gezond`); break; } catch { await new Promise((r) => setTimeout(r, 100)); }
  }
  const ctx = (n) => ({ installatie: "ins-" + n, aanroep_token: "x", instellingen: {} });
  const voertuig = async (n = 1) => (await fetch(`http://127.0.0.1:${poort}/voertuig`, {
    method: "POST", body: JSON.stringify({ wil: ["energie"], context: ctx(n) }) })).json();
  const actie = async (a, n = 1) => (await fetch(`http://127.0.0.1:${poort}/actie`, {
    method: "POST", body: JSON.stringify({ actie: a, context: ctx(n) }) })).json();
  const blok = async (n = 1) => (await fetch(`http://127.0.0.1:${poort}/blok/accu`, {
    method: "POST", body: JSON.stringify({ context: ctx(n) }) })).json();
  return { tesla, voertuig, actie, blok };
}

test("voertuig: alle velden die Tesla geeft, geen plek, en daarna uit de cache", async (t) => {
  const { tesla, voertuig } = await opzet(t);
  const v = await voertuig();
  assert.equal(v.accu_pct, 64);
  assert.equal(v.bereik_km, 322);
  assert.equal(v.laadt, true);
  assert.equal(v.laadvermogen_kw, 11);
  assert.equal(v.laadlimiet_pct, 80);
  assert.equal(v.vol_over_min, 95);
  assert.equal(v.buiten_c, 7.5);
  assert.equal(v.km_stand, 16093);
  assert.equal(v.voertuig_id, "VIN123");
  assert.equal(v.model, "Tesla Model Y");
  assert.equal("lat" in v || "lon" in v || "koers" in v, false);
  assert.deepEqual(tesla.telling, { "/api/1/vehicles": 1, "/api/1/vehicles/VIN123/vehicle_data": 1 });
  await voertuig();                                          // binnen 5 min (laden): uit de cache
  assert.equal(tesla.telling["/api/1/vehicles/VIN123/vehicle_data"], 1);
});

test("VIN onthouden: Ververs kost daarna één aanvraag; slapend nooit wekken", async (t) => {
  const { tesla, voertuig, actie } = await opzet(t);
  await voertuig();
  await actie("ververs");
  assert.deepEqual(tesla.telling, { "/api/1/vehicles": 1, "/api/1/vehicles/VIN123/vehicle_data": 2 });
  tesla.online = false;
  const r = await actie("ververs");
  assert.match(JSON.stringify(r), /laapt/);
  assert.equal(tesla.telling["/api/1/vehicles/VIN123/wake_up"], undefined);
  assert.equal((await voertuig()).accu_pct, 64);            // de laatst bekende stand blijft
  await actie("wekken");                                     // alleen met de knop
  assert.equal(tesla.telling["/api/1/vehicles/VIN123/wake_up"], 1);
});

test("429: daarna niets meer naar Tesla tot de Retry-After voorbij is", async (t) => {
  const { tesla, voertuig, actie } = await opzet(t);
  tesla.antwoord429 = true;
  await voertuig(2);
  const n = Object.values(tesla.telling).reduce((a, b) => a + b, 0);
  await actie("ververs", 2);
  await actie("ververs", 2);
  await voertuig(2);
  assert.equal(Object.values(tesla.telling).reduce((a, b) => a + b, 0), n);
});

test("trage eerste lezing: meteen even geduld, de stand komt in de achtergrond, één lezing tegelijk", async (t) => {
  const { tesla, voertuig, blok } = await opzet(t);
  tesla.vertraging = 2500;                                    // langer dan het budget (in deze test 1 s)
  const t0 = Date.now();
  const [b, v] = await Promise.all([blok(3), voertuig(3)]);
  assert.ok(Date.now() - t0 < 2000, "antwoord binnen het budget");
  assert.equal(b.regels[0], "Even geduld");
  assert.deepEqual(v, {});
  assert.equal(tesla.telling["/api/1/vehicles/VIN123/vehicle_data"], 1);   // samen één lezing
  await new Promise((r) => setTimeout(r, 2000));
  const na = await voertuig(3);
  assert.equal(na.accu_pct, 64);                              // uit de achtergrond, zonder nieuwe aanvraag
  assert.equal(tesla.telling["/api/1/vehicles/VIN123/vehicle_data"], 1);
});
