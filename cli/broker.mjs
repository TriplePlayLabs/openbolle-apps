// Testbroker in Node: speelt de terugroep-API van de broker na, zoals tools/testbroker.py.
//   GET/PUT/DELETE /plugin/v1/opslag/<sleutel>   opslag in het geheugen (recht opslag:klein)
//   GET /plugin/v1/data/<soort>                   voorbeelddata uit tools/voorbeelddata.json (recht data:*)
//   GET /plugin/v1/oauth/token                    409: lokaal is er nooit een gekoppelde dienst
import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { join } from "node:path";
import { PAKKET } from "./gedeeld.mjs";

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
