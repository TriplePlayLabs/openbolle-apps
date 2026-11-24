# openBolle app in TypeScript

A small helper for apps in TypeScript: one file, `src/openbolle.ts`, with no dependencies (only `node:http` and
`fetch` from Node 22). It does the same as the Python template:

- `POST /mcp`: `tools/list` and `tools/call` (JSON-RPC). If a tool throws, the language model gets
  `Dat lukt nu niet (TypeError).` with `isError: true`; never the message or the stack.
- `POST /blok/<id>`: the screen of your app (blok v2, BolleOS 1.2). If that fails, it says `Nu niet op te halen (...)`.
- `POST /actie`: a tap on Bolle (right `vragen:stellen`), handled by `actie` in `maakPlugin`. Without a handler: 404.
- `GET /gezond`: `{"ok": true}`.
- Requests larger than 64 KB are refused (413). Nothing is logged.

There is no npm package (yet). The template `sjabloon/mijnapp-ts` has a copy of `src/openbolle.ts`; start there.

## Usage

```ts
import { maakPlugin, broker, kaarten } from "./openbolle.js";

maakPlugin({
  tools: {
    // must be exactly the tools in app.yaml
    hallo: (ctx, args) => `Hallo ${typeof args.naam === "string" ? args.naam : "daar"}!`,

    files: async (ctx) => {
      const j = await broker(ctx).data<{ files: { weg: string }[] }>("verkeer", { soort: "file", n: 8 });
      return j.files.map((f) => f.weg).join("; ") || "Geen files.";
    },
  },
  blokken: {
    files: async (ctx) => kaarten("Files", [{ titel: "A2: 4 km", tekst: "Tussen Utrecht en Amsterdam", bron: "NDW" }]),
  },
});
```

## Screens

A block is one of five kinds of screen. The helpers build them, with types that carry the limits (see the table in
the [root README](../../README.md#what-bolle-shows)):

```ts
import { waarde, kaarten, vraag, lijst, knoppen, schermen } from "./openbolle.js";

waarde("Tesla", "78%", { meter: 78, meter2: 80, regel: "312 km bereik", knop: { tekst: "Ververs", actie: "ververs" } });
kaarten("In de buurt", [{ titel: "Domtoren", tekst: "0,4 km · kerktoren", bron: "Wikipedia" }]);
vraag("Garage", { tekst: "Garage staat open. Dicht doen?", ja: "Dicht", nee: "Laat", actie: "garage-dicht" });
lijst("Thuis", [{ tekst: "Plafond", pictogram: "lamp", aan: true, actie: "lamp-1" }, { tekst: "Binnen", waarde: "20,5°" }]);
knoppen("Auto", [{ tekst: "Ververs", actie: "ververs", pictogram: "klok" }, { tekst: "Wekken", actie: "wekken", pictogram: "auto" }]);

// up to 4 screens; blok, kleur, regels and melding belong to the block
schermen("Tesla", [waarde("Tesla", "78%", { meter: 78 }), knoppen("Tesla", [...])], { blok: "accu", kleur: "#E31937" });
```

Keep `titel`, `waarde`, `meter` and `regels` at the top level too if an older Bolle (BolleOS 1.1) should show
something: it ignores the rest.

## Taps

With the right `vragen:stellen` a button, a switch or an answer to a question reaches `actie`. Return what Bolle shows
big for a moment (up to 40 characters), or `{ tekst, melding }`. It never comes while driving: the platform refuses
that itself.

```ts
maakPlugin({
  tools: { ... }, blokken: { ... },
  actie: async (ctx, a) => {            // a = { blok, actie, antwoord: "ja" | "nee" | "tik" | "aan" | "uit" }
    if (a.actie === "lamp-1") { await zet(ctx, a.antwoord === "aan"); return `Plafond ${a.antwoord}`; }
    return "Dat kan deze app niet";
  },
});
```

A tool returns a text, or `{ tekst, fout: true }` if it failed but you want to say what is wrong yourself (for example:
not connected yet).

## An alert with sound

With the right `meldingen:sturen` a tool can return an alert next to its text. Bolle shows it in its own style once the
answer has been spoken, and plays the sound you choose:

```ts
lampenUit: async () => ({
  tekst: "De lampen in de woonkamer zijn uit.",
  melding: alarm("Lampen uit", "home", { kleur: "ok", geluid: "UI_CONNECTED" }),
}),
```

The names of the icons, colours and sounds are in `schema/bolleos.json`. `dev` and the simulator tell you when a name
does not exist.

An alert can also come by itself, without a question (for example: the car's alarm). Put `melding` in your block for
as long as it is going on, with an `id` that stays the same while it is about the same thing; you need both
`blokken:tonen` and `meldingen:sturen`. The platform passes each alert to Bolle once:

```ts
accu: async () => ({
  ...waarde("Accu", "78%", { meter: 78, regel: "312 km bereik" }),
  melding: alarm("Klaar met laden", "bolt", { kleur: "ok", geluid: "SFX_MSG", id: "laden-klaar-1732451200" }),
}),
```

There are two forms. `alarm(titel, icoon, { kleur, geluid, id })` looks like a speed camera: `titel` up to 27 bytes,
and `kleur` only `info`, `ok`, `gevaar`, `ernstig`, `agenda` or `telefoon` (any other colour and the platform drops
the alert). `bericht(titel, tekst, { kleur, id })` looks like a WhatsApp message: a bar with your app's name, `titel`
up to 23 bytes, `tekst` up to 70, your own `#RRGGBB` colour; afterwards it is in Berichten. Only a block can send a
`bericht`; a tool's alert is always an alarm.

## Callback API

`broker(ctx)` uses the `aanroep_token` from the context and the address in `BROKER_URL` (default
`http://plugins:8000`, as in the container on the platform; with `tools/testbroker.py` that is
`BROKER_URL=http://127.0.0.1:8000`).

| Function | Path | Right |
|---|---|---|
| `data(soort, params)` | `GET /plugin/v1/data/<soort>?...` | `data:verkeer`, `data:laadpalen` |
| `opslag.lees(sleutel)` | `GET /plugin/v1/opslag/<sleutel>` (returns `null` if nothing is stored) | `opslag:klein` |
| `opslag.zet(sleutel, waarde)` | `PUT /plugin/v1/opslag/<sleutel>` | `opslag:klein` |
| `opslag.wis(sleutel)` | `DELETE /plugin/v1/opslag/<sleutel>` | `opslag:klein` |
| `oauthToken()` | `GET /plugin/v1/oauth/token` (returns `null` if not connected yet) | `oauth` in your manifest |

If the broker answers with anything other than 2xx you get a `BrokerFout` with `status` (403: the right is missing,
413: storage full).

## Reaching the internet

An app with the right `netwerk:uitgaand` reaches only the hosts in `netwerk.uitgaand`, through the platform's
outbound proxy. The platform sets `HTTPS_PROXY`; Node's `fetch` uses it only when `NODE_USE_ENV_PROXY=1` is set. The
Dockerfile of the TypeScript template sets it. If you write your own Dockerfile, keep that line: without it every
`fetch` to the outside fails on the platform, while it works on your own computer.

## Checking

```bash
npm install
npm run controleer      # tsc --noEmit
```

If you change `src/openbolle.ts`, copy it to `sjabloon/mijnapp-ts/src/` too. The check on GitHub verifies that both
are equal.
