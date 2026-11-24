/**
 * Hulpje voor een openBolle-plugin in TypeScript (pluginprotocol 1.0). Geen afhankelijkheden: alleen node:http en fetch (Node 22).
 *
 * Een plugin is een HTTP-server op poort 8080:
 *   POST /mcp        tools/list | tools/call (JSON-RPC). De broker zet "context" in het verzoek.
 *   POST /blok/<id>  inhoud van een blok: {"titel", "waarde" (kort, voor de tegel), "regels": [...]}
 *   GET  /gezond     200 als alles goed is
 *
 * Gebruik:
 *   import { maakPlugin } from "./openbolle.js";
 *   maakPlugin({ tools: { hallo: (ctx, args) => `Hallo ${args.naam ?? "daar"}!` } });
 *
 * De bron staat in sdk/typescript/src/openbolle.ts van openbolle-plugins. Het sjabloon (sjabloon/mijnplugin-ts) heeft
 * een kopie, zodat het werkt zonder npm-pakket. Pas de bron aan en kopieer hem daarna; `npm run kopie` in het sjabloon
 * controleert of de kopie nog gelijk is.
 */
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";

// ---------------------------------------------------------------- typen

/** Instellingen die de gebruiker koos (sleutels uit `instellingen` in plugin.yaml). */
export type Instellingen = Record<string, unknown>;

/** Plek van Bolle, al afgerond door de broker (locatie:afgerond ca. 1 km, locatie:precies ca. 100 m). */
export interface Locatie {
  lat: number;
  lon: number;
}

/** Wat de broker per aanroep meestuurt. Alleen wat je plugin mag weten; nooit het apparaat of de gebruiker. */
export interface Context {
  /** Pseudoniem van de installatie. */
  installatie: string;
  instellingen: Instellingen;
  /** Alleen met locatie:afgerond of locatie:precies, en alleen als Bolle weet waar hij is. */
  locatie?: Locatie;
  /** Alleen met rit:status. */
  rijdt?: boolean;
  /** Kortlevend token voor de terugroep-API van de broker (zie broker()). */
  aanroep_token: string;
  taal?: string;
  verzoek_id?: string;
}

/** Argumenten die het taalmodel meegeeft, volgens `parameters` in plugin.yaml. Controleer ze zelf. */
export type Argumenten = Record<string, unknown>;

/**
 * Een melding op het scherm van Bolle, met geluid. Alleen met het recht `meldingen:sturen`. Bolle toont hem in zijn
 * eigen stijl zodra het antwoord is uitgesproken. De namen staan in de naslag van BolleOS (schema/bolleos.json).
 */
export interface Melding {
  /** Kort: hooguit 27 bytes (ongeveer 24 tekens). */
  titel: string;
  /** Naam van een icoon van BolleOS, bijvoorbeeld `check`, `home` of `warn`. */
  icoon: string;
  /** Naam van een kleur van BolleOS (`info`, `ok`, `gevaar`, …) of `#RRGGBB`. Standaard `info`. */
  kleur?: string;
  /** Naam van een geluid van BolleOS, bijvoorbeeld `SFX_MSG`. Weglaten = stil. */
  geluid?: string;
}

/**
 * Een tekst voor het taalmodel, of een tekst met `fout: true` als het niet lukte (bijvoorbeeld: nog niet gekoppeld).
 * Met `melding` toont Bolle na het antwoord ook een melding (recht `meldingen:sturen`).
 */
export type ToolResultaat = string | { tekst: string; fout?: boolean; melding?: Melding };

export type ToolHandler = (ctx: Context, args: Argumenten) => ToolResultaat | Promise<ToolResultaat>;

/**
 * Een melding uit zichzelf, in een blok (rechten `blokken:tonen` en `meldingen:sturen`). Zet hem in het blok zolang het
 * speelt; het platform stuurt elke melding één keer door. Een nieuwe `id` (of zonder `id` een nieuwe titel) is een nieuwe.
 */
export interface BlokMelding extends Melding {
  /** Hooguit 64 tekens. Blijft gelijk zolang het om hetzelfde gaat. */
  id?: string;
}

/** Inhoud van het scherm van je plugin. Zie "Schermen en blokken" in de documentatie. */
export interface Blok {
  /** Klein boven de waarde, max. 16 tekens. Leeg = de titel uit plugin.yaml. */
  titel: string;
  /** Groot in het midden, ca. 10 tekens, en op het beginscherm naast je naam. Geen waarde en geen meter = een lijst. */
  waarde?: string;
  /** Eén regel per stuk (te lang = puntjes): Bolle toont er 3 (een lijst: 5), de assistent leest er 6. */
  regels?: string[];
  /** Optioneel 0..100: Bolle tekent een ring langs de rand (bijvoorbeeld de accu). In de kleur van Bolle, niet van de plugin. */
  meter?: number;
  /** Optioneel: een melding uit zichzelf, zolang het speelt. */
  melding?: BlokMelding;
}

export type BlokHandler = (ctx: Context) => Blok | Promise<Blok>;

export interface PluginOpties {
  /** Moet precies gelijk zijn aan de tools in plugin.yaml. */
  tools: Record<string, ToolHandler>;
  /** Per blok-id uit plugin.yaml. */
  blokken?: Record<string, BlokHandler>;
  /** Standaard 8080, of POORT uit de omgeving (handig om lokaal te testen). */
  poort?: number;
}

// ---------------------------------------------------------------- server

const MAX_BODY = 64 * 1024;

/** Korte naam van een fout, zonder melding of stack (daar kunnen gegevens van gebruikers in staan). */
function foutNaam(e: unknown): string {
  if (e instanceof Error) return e.constructor.name || e.name || "Error";
  return typeof e;
}

function stuur(res: ServerResponse, code: number, obj: unknown): void {
  const b = Buffer.from(JSON.stringify(obj));
  res.writeHead(code, { "Content-Type": "application/json", "Content-Length": b.length });
  res.end(b);
}

/** Leest de body, max. 64 KB. Geeft null als hij te groot is. */
function leesBody(req: IncomingMessage): Promise<Buffer | null> {
  return new Promise((klaar, mislukt) => {
    const delen: Buffer[] = [];
    let n = 0;
    let teGroot = false;
    req.on("data", (d: Buffer) => {
      if (teGroot) return;
      n += d.length;
      if (n > MAX_BODY) { teGroot = true; delen.length = 0; } else delen.push(d);
    });
    req.on("end", () => klaar(teGroot ? null : Buffer.concat(delen)));
    req.on("error", mislukt);
  });
}

function alsObject(x: unknown): Record<string, unknown> {
  return x && typeof x === "object" && !Array.isArray(x) ? (x as Record<string, unknown>) : {};
}

async function mcp(rq: Record<string, unknown>, tools: Record<string, ToolHandler>): Promise<unknown> {
  const rid = rq.id ?? null;
  const p = alsObject(rq.params);
  if (rq.method === "tools/list") {
    return { jsonrpc: "2.0", id: rid, result: { tools: Object.keys(tools).map((name) => ({ name })) } };
  }
  const naam = typeof p.name === "string" ? p.name : "";
  if (rq.method === "tools/call" && Object.hasOwn(tools, naam)) {
    let tekst: string;
    let fout = false;
    let melding: Melding | undefined;
    try {
      const r = await tools[naam]!(alsObject(rq.context) as unknown as Context, alsObject(p.arguments));
      if (typeof r === "string") tekst = r;
      else { tekst = String(r.tekst); fout = Boolean(r.fout); melding = r.melding; }
    } catch (e) {
      tekst = `Dat lukt nu niet (${foutNaam(e)}).`;
      fout = true;
    }
    return { jsonrpc: "2.0", id: rid, result: { content: [{ type: "text", text: tekst }], isError: fout, ...(melding && !fout ? { melding } : {}) } };
  }
  return { jsonrpc: "2.0", id: rid, error: { code: -32601, message: "onbekend" } };
}

async function behandel(req: IncomingMessage, res: ServerResponse, o: PluginOpties): Promise<void> {
  const pad = (req.url ?? "/").split("?")[0]!;
  if (req.method === "GET") return pad === "/gezond" ? stuur(res, 200, { ok: true }) : stuur(res, 404, {});
  if (req.method !== "POST") return stuur(res, 405, {});
  const blokId = pad.startsWith("/blok/") ? decodeURIComponent(pad.slice(6)) : null;
  if (pad !== "/mcp" && (blokId === null || !o.blokken || !Object.hasOwn(o.blokken, blokId))) return stuur(res, 404, {});

  if (Number(req.headers["content-length"] ?? 0) > MAX_BODY) {
    res.setHeader("Connection", "close");
    return stuur(res, 413, {});
  }
  const body = await leesBody(req);
  if (body === null) return stuur(res, 413, {});
  let rq: Record<string, unknown>;
  try { rq = alsObject(body.length ? JSON.parse(body.toString("utf8")) : {}); } catch {
    return stuur(res, 400, { jsonrpc: "2.0", id: null, error: { code: -32700, message: "geen geldige JSON" } });
  }

  if (blokId !== null) {
    try {
      const b = await o.blokken![blokId]!(alsObject(rq.context) as unknown as Context);
      return stuur(res, 200, { titel: b.titel ?? "", waarde: b.waarde ?? "", regels: b.regels ?? [],
        ...(typeof b.meter === "number" ? { meter: Math.max(0, Math.min(100, Math.round(b.meter))) } : {}),
        ...(b.melding ? { melding: b.melding } : {}) });
    } catch (e) {
      // lege titel: de broker toont dan de titel uit plugin.yaml
      return stuur(res, 200, { titel: "", waarde: "", regels: [`Nu niet op te halen (${foutNaam(e)}).`] });
    }
  }
  return stuur(res, 200, await mcp(rq, o.tools));
}

/** Start de plugin op poort 8080 (of `poort`, of POORT). Logt niets over gebruikers. */
export function maakPlugin(o: PluginOpties): Server {
  const server = createServer((req, res) => {
    behandel(req, res, o).catch(() => { if (!res.headersSent) stuur(res, 500, {}); else res.destroy(); });
  });
  server.requestTimeout = 10_000;
  server.headersTimeout = 5_000;
  server.listen(o.poort ?? (Number(process.env.POORT) || 8080), "0.0.0.0");
  // netjes stoppen als Docker het vraagt (node als proces 1 doet dat niet vanzelf)
  for (const s of ["SIGTERM", "SIGINT"] as const) process.once(s, () => { server.close(); process.exit(0); });
  return server;
}

// ---------------------------------------------------------------- terugroep-API van de broker

/** Adres van de broker; het platform zet BROKER_URL in de container. Lokaal: BROKER_URL=http://127.0.0.1:8000 */
export const BROKER_URL = process.env.BROKER_URL ?? "http://plugins:8000";

/** De broker gaf geen 2xx. `status` is de HTTP-code (403: recht ontbreekt, 404: niet gevonden, 413: opslag vol). */
export class BrokerFout extends Error {
  readonly status: number;
  constructor(status: number) {
    super(`broker antwoordde ${status}`);
    this.status = status;
  }
}

export type Params = Record<string, string | number | boolean | undefined | null>;

/**
 * Terugroep-API met het aanroep_token uit de context:
 *   data("verkeer", { soort: "file", n: 8 })   GET /plugin/v1/data/verkeer?...       (recht data:verkeer of data:laadpalen)
 *   opslag.lees/zet/wis("sleutel")             /plugin/v1/opslag/<sleutel>            (recht opslag:klein)
 *   oauthToken()                               GET /plugin/v1/oauth/token             (oauth in plugin.yaml); null = nog niet gekoppeld
 */
export function broker(ctx: Context, timeoutMs = 3000) {
  function vraag(methode: string, pad: string, body?: string): Promise<Response> {
    return fetch(BROKER_URL + "/plugin/v1" + pad, {
      method: methode,
      headers: {
        Authorization: "Bearer " + ctx.aanroep_token,
        ...(body !== undefined ? { "Content-Type": "application/octet-stream" } : {}),
      },
      body,
      signal: AbortSignal.timeout(timeoutMs),
    });
  }
  const sleutelPad = (sleutel: string) => "/opslag/" + encodeURIComponent(sleutel);

  return {
    /** Data van het platform, bijvoorbeeld data("laadpalen", { lat, lon, r: 5 }) of data("laadpaal/" + id). */
    async data<T = unknown>(soort: string, params: Params = {}): Promise<T> {
      const q = new URLSearchParams();
      for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null) q.set(k, String(v));
      const pad = "/data/" + soort.split("/").map(encodeURIComponent).join("/") + (q.size ? "?" + q : "");
      const r = await vraag("GET", pad);
      if (!r.ok) throw new BrokerFout(r.status);
      return (await r.json()) as T;
    },
    opslag: {
      /** De waarde, of null als er niets onder die sleutel staat. Sleutel: a-z, 0-9, _ . - (max. 64). */
      async lees(sleutel: string): Promise<string | null> {
        const r = await vraag("GET", sleutelPad(sleutel));
        if (r.status === 404) return null;
        if (!r.ok) throw new BrokerFout(r.status);
        return await r.text();
      },
      async zet(sleutel: string, waarde: string): Promise<void> {
        const r = await vraag("PUT", sleutelPad(sleutel), waarde);
        if (!r.ok) throw new BrokerFout(r.status);
      },
      async wis(sleutel: string): Promise<void> {
        const r = await vraag("DELETE", sleutelPad(sleutel));
        if (!r.ok) throw new BrokerFout(r.status);
      },
    },
    /** Kortlevend token van de gekoppelde dienst, of null als de gebruiker nog niet gekoppeld is. */
    async oauthToken(): Promise<string | null> {
      const r = await vraag("GET", "/oauth/token");
      if (r.status === 409) return null;
      if (!r.ok) throw new BrokerFout(r.status);
      const j = (await r.json()) as { access_token?: string };
      if (!j.access_token) throw new BrokerFout(r.status);
      return j.access_token;
    },
  };
}
