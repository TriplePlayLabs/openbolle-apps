// Testbroker in Node: speelt de terugroep-API van de broker na, zoals tools/testbroker.py, en (Apparaat, hieronder)
// wat de broker voor Bolle doet: het hoofdblok, de lijst /v1/plugins en meldingen uit een blok.
//   GET/PUT/DELETE /plugin/v1/opslag/<sleutel>   opslag in het geheugen (recht opslag:klein)
//   GET /plugin/v1/data/<soort>                   voorbeelddata uit tools/voorbeelddata.json (recht data:*)
//   GET /plugin/v1/oauth/token                    409: lokaal is er nooit een gekoppelde dienst
import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { join } from "node:path";
import { hoofdblok } from "./bolle-usb.mjs";
import { PAKKET, controleerMelding, leesNamen } from "./gedeeld.mjs";

export { hoofdblok };

const tekens = (s, n) => Array.from(String(s)).slice(0, n).join("");          /* Python: str(x)[:n] */
const pyRound = (x) => { const r = Math.round(x); return Math.abs(x % 1) === 0.5 && r % 2 ? r - 1 : r; };   /* round() van Python */

/**
 * De kant van het apparaat, zoals de echte broker hem doet (bolle/platform/plugins/broker.py: blok_van, blok_melding,
 * melding_van en GET /v1/plugins). Eén per dev-sessie: de broker onthoudt per installatie welke melding uit een blok
 * al naar Bolle ging.
 */
export class Apparaat {
  constructor(m, namen = leesNamen()) {
    this.m = m;
    this.namen = namen;
    this.rechten = new Set(m.rechten ?? []);
    this.gezien = null;               /* sleutel van de laatste melding uit een blok (melding_gezien in de broker) */
  }

  /** Vergeet welke melding al gestuurd is (alsof de app opnieuw geïnstalleerd is). */
  vergeet() { this.gezien = null; }

  /**
   * blok_melding(): de melding uit een vers blok gaat één keer naar Bolle. Sleutel: "id" (hooguit 64 tekens), anders de
   * titel. Geen (geldige) melding in het blok: de broker vergeet de vorige, dan mag dezelfde later weer.
   * Geeft { melding (zoals hij naar Bolle gaat, of null), nieuw (gaat hij nu naar Bolle), reden (waarom niet) }.
   */
  meldingUitBlok(j) {
    const x = j && typeof j === "object" ? j.melding : undefined;
    if (x === undefined || x === null) { this.gezien = null; return { melding: null, nieuw: false }; }
    const k = controleerMelding(x, this.rechten, this.namen);
    if (!k.melding) { this.gezien = null; return { melding: null, nieuw: false, reden: k.reden }; }
    const sleutel = x.id !== undefined && x.id !== null ? tekens(x.id, 64) : k.melding.titel;
    if (!sleutel) { this.gezien = null; return { melding: k.melding, nieuw: false, reden: "id is leeg" }; }
    if (this.gezien === sleutel) return { melding: k.melding, nieuw: false, reden: `al gestuurd (${x.id != null ? "zelfde id" : "zelfde titel"})` };
    this.gezien = sleutel;
    return { melding: k.melding, nieuw: true };
  }

  /**
   * blok_van(): het blok zoals Bolle het krijgt. `j` is het ruwe antwoord van de app (null als dat mislukte), `b` het
   * blok uit plugin.yaml. rijdt: true/false/null (van Bolle zelf). meld: zoals bij de lijst (/v1/plugins); alleen dan gaan
   * meldingen mee, en alleen uit het hoofdblok. Geeft { blok (null zonder recht blokken:tonen), melding }.
   */
  blok(b, j, { rijdt = null, meld = false } = {}) {
    if (!b || !this.rechten.has("blokken:tonen")) return { blok: null, melding: { melding: null, nieuw: false } };
    const verborgen = rijdt === true && (b.rijden ?? "volledig") === "verborgen";
    const magMelden = meld && this.rechten.has("meldingen:sturen") && b === hoofdblok(this.m);
    if (verborgen && !magMelden) return { blok: { titel: b.titel, waarde: "", regels: [] }, melding: { melding: null, nieuw: false } };
    const vers = Boolean(j && typeof j === "object" && !Array.isArray(j));
    if (!vers) j = {};
    const uit = {
      titel: tekens(j.titel || b.titel, 24),
      waarde: tekens(j.waarde || "", 24),
      regels: (Array.isArray(j.regels) ? j.regels : []).map((x) => tekens(x, 120)).slice(0, 6),
    };
    const mt = j.meter;
    if (typeof mt === "number" && Number.isFinite(mt) && mt >= 0 && mt <= 100) uit.meter = pyRound(mt);
    if (rijdt === true && b.rijden === "eenregel") uit.regels = uit.regels.slice(0, 1);
    let melding = { melding: null, nieuw: false };
    if (meld && vers && b === hoofdblok(this.m)) melding = this.meldingUitBlok(j);
    if (verborgen) return { blok: { titel: uit.titel, waarde: "", regels: [] }, melding };
    return { blok: uit, melding };
  }

  /** Een item van GET /v1/plugins: wat Bolle van deze app weet (lijst, beginscherm, meldingen). */
  lijstItem(bl, melding = null) {
    const m = this.m;
    const item = { id: m.id, naam: m.naam, versie: m.versie, kort: m.beschrijving?.kort ?? "", pictogram: m.pictogram,
      waarde: bl?.waarde ?? "", koppelen: Boolean(m.oauth) };       /* lokaal is een app nooit gekoppeld */
    if (bl && "meter" in bl) item.meter = bl.meter;
    if (melding) item.melding = melding;
    if (m.logo) item.logo = m.versie;
    return item;
  }

  /** De regel onder de klok op het beginscherm (om de beurt met de temperatuur), of null als Bolle hem niet toont. */
  thuisRegel(item) {
    if (!item?.waarde || item.koppelen) return null;
    return `${item.naam} ${item.waarde}`;
  }
}

const RECHT_VOOR_DATA = { laadpalen: "data:laadpalen", laadpaal: "data:laadpalen", verkeer: "data:verkeer", flitspalen: "data:verkeer" };

/** Start de testbroker. `rechten`: de rechten uit plugin.yaml. `log(regel)` krijgt elke aanroep. */
export function startBroker({ poort, rechten = [], log = () => {} }) {
  const token = randomBytes(16).toString("base64url");
  const opslag = new Map();
  const r = new Set(rechten);

  const server = createServer((req, res) => {
    const stuur = (code, body, type = "application/json") => {
      const b = Buffer.isBuffer(body) ? body : Buffer.from(typeof body === "string" ? body : JSON.stringify(body));
      res.writeHead(code, { "Content-Type": type, "Content-Length": b.length });
      res.end(b);
    };
    const pad = (req.url ?? "/").split("?")[0];
    const klaar = (code, body, type) => { log(`${req.method} ${pad} → ${code}`); stuur(code, body, type); };
    if (req.headers.authorization !== "Bearer " + token) return klaar(401, { fout: "token" });

    if (pad.startsWith("/plugin/v1/opslag/")) {
      if (!r.has("opslag:klein")) return klaar(403, { fout: "recht opslag:klein ontbreekt" });
      const sleutel = decodeURIComponent(pad.slice("/plugin/v1/opslag/".length));
      if (req.method === "GET") {
        return opslag.has(sleutel) ? klaar(200, opslag.get(sleutel), "application/octet-stream") : klaar(404, {});
      }
      if (req.method === "PUT") {
        const delen = [];
        req.on("data", (d) => delen.push(d));
        req.on("end", () => { opslag.set(sleutel, Buffer.concat(delen)); klaar(204, ""); });
        return;
      }
      if (req.method === "DELETE") { opslag.delete(sleutel); return klaar(204, ""); }
      return klaar(405, {});
    }
    if (req.method === "GET" && pad.startsWith("/plugin/v1/data/")) {
      const vb = JSON.parse(readFileSync(join(PAKKET, "tools", "voorbeelddata.json"), "utf8"));
      const sleutel = pad.startsWith("/plugin/v1/data/laadpaal/") ? "laadpaal" : pad.split("/").pop();
      const recht = RECHT_VOOR_DATA[sleutel];
      if (recht && !r.has(recht)) return klaar(403, { fout: `recht ${recht} ontbreekt` });
      return sleutel in vb ? klaar(200, vb[sleutel]) : klaar(404, {});
    }
    if (req.method === "GET" && pad === "/plugin/v1/oauth/token") return klaar(409, { fout: "niet gekoppeld (testbroker)" });
    klaar(404, {});
  });
  return new Promise((ok, mislukt) => {
    server.once("error", mislukt);
    server.listen(poort, "127.0.0.1", () => ok({ server, token, opslag }));
  });
}
