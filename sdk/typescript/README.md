# openBolle plugin in TypeScript

A small helper for plugins in TypeScript: one file, `src/openbolle.ts`, with no dependencies (only `node:http` and
`fetch` from Node 22). It does the same as the Python template:

- `POST /mcp`: `tools/list` and `tools/call` (JSON-RPC). If a tool throws, the language model gets
  `Dat lukt nu niet (TypeError).` with `isError: true`; never the message or the stack.
- `POST /blok/<id>`: the content of a tile or list. If that fails, it says `Nu niet op te halen (...)`.
- `GET /gezond`: `{"ok": true}`.
- Requests larger than 64 KB are refused (413). Nothing is logged.

There is no npm package (yet). The template `sjabloon/mijnplugin-ts` has a copy of `src/openbolle.ts`; start there.

## Usage

```ts
import { maakPlugin, broker } from "./openbolle.js";

maakPlugin({
  tools: {
    // must be exactly the tools in plugin.yaml
    hallo: (ctx, args) => `Hallo ${typeof args.naam === "string" ? args.naam : "daar"}!`,

    files: async (ctx) => {
      const j = await broker(ctx).data<{ files: { weg: string }[] }>("verkeer", { soort: "file", n: 8 });
      return j.files.map((f) => f.weg).join("; ") || "Geen files.";
    },
  },
  blokken: {
    files: async (ctx) => ({ titel: "Files", waarde: "2 files", regels: ["A2: 4 km", "A12: 2 km"] }),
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
  melding: { titel: "Lampen uit", icoon: "home", kleur: "ok", geluid: "UI_CONNECTED" },
}),
```

The names of the icons, colours and sounds are in `schema/bolleos.json`. `dev` and the simulator tell you when a name
does not exist.

An alert can also come by itself, without a question (for example: the car's alarm). Put `melding` in your block for
as long as it is going on, with an `id` that stays the same while it is about the same thing; you need both
`blokken:tonen` and `meldingen:sturen`. The platform passes each alert to Bolle once:

```ts
accu: async () => ({
  titel: "Accu", waarde: "78%", meter: 78, regels: ["312 km bereik"],
  melding: { id: "laden-klaar-1732451200", titel: "Klaar met laden", icoon: "bolt", kleur: "ok", geluid: "SFX_MSG" },
}),
```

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

A plugin with the right `netwerk:uitgaand` reaches only the hosts in `netwerk.uitgaand`, through the platform's
outbound proxy. The platform sets `HTTPS_PROXY`; Node's `fetch` uses it only when `NODE_USE_ENV_PROXY=1` is set. The
Dockerfile of the TypeScript template sets it. If you write your own Dockerfile, keep that line: without it every
`fetch` to the outside fails on the platform, while it works on your own computer.

## Checking

```bash
npm install
npm run controleer      # tsc --noEmit
```

If you change `src/openbolle.ts`, copy it to `sjabloon/mijnplugin-ts/src/` too. The check on GitHub verifies that both
are equal.
