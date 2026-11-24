# Template: an app in TypeScript

The same as `sjabloon/mijnplugin` (Python), but in TypeScript: an app for Bolle with one tool and one block, both called
`hallo`. Technically an app is a plugin: the folder `plugins/`, the API and the code still use that word.

```
app.yaml               the manifest (runtime.taal: node)
src/plugin.ts          your code: the tools and the block
src/openbolle.ts       the server and the callback API (a copy of sdk/typescript; do not edit)
Dockerfile             builds with tsc, runs on node:22-alpine as a normal user, port 8080
controleer-kopie.mjs   checks that src/openbolle.ts still equals the source
```

## Getting started

The fastest way: `npx github:jolynstudios/openbolle-apps nieuw <your-id> --taal typescript`, then in that folder
`npx github:jolynstudios/openbolle-apps dev` (installs, builds and starts everything, with Bolle in the browser; with `--bolle` also on your own Bolle over USB, in debug mode).
By hand:

1. Copy this folder to `plugins/<your-id>/` and set `id` in `app.yaml` to the folder name.
2. Edit `app.yaml` and `src/plugin.ts`. The names in `tools: { ... }` must be exactly the tools in the manifest.
3. Build and start (Node 22 or newer):
   ```
   npm install
   npm run dev                       # tsc, then node dist/plugin.js on port 8080
   POORT=8081 npm start              # on another port
   ```
4. Try it, from the root of the repo:
   ```
   BROKER_URL=http://127.0.0.1:8000 npm start --prefix plugins/<your-id> &
   python3 tools/testbroker.py plugins/<your-id> hallo '{"naam": "Anna"}'
   python3 tools/controleer.py plugins/<your-id>
   python3 tools/controleer.py --contract plugins/<your-id>   # with Docker
   ```

## Tools and blocks

```ts
import { maakPlugin, broker } from "./openbolle.js";

maakPlugin({
  tools: {
    hallo: (ctx, args) => `Hallo ${typeof args.naam === "string" ? args.naam : "daar"}!`,
  },
  blokken: {
    // id from the manifest; needs the right blokken:tonen
    hallo: (ctx) => ({ titel: "Hallo", waarde: "14:05", meter: 58, regels: ["Eerste regel", "Tweede regel"] }),
  },
});
```

## What Bolle shows

Your app never draws anything itself. It returns a block (`Blok` in `openbolle.ts`), and Bolle draws it in its own style:

- **The app's own screen.** Your logo at the top, `titel` small (up to 16 characters), `waarde` big in the middle (keep it
  short: about 10 characters), `meter` (0 to 100, optional) as a ring along the edge, and up to 3 `regels` below, one
  line each (too long ends in dots). The voice assistant reads up to 6 lines.
- **A list.** Without `waarde` and without `meter` the screen becomes a list of up to 5 lines, all the same size.
- **The home screen.** If the block has a `waarde`, it takes turns with the temperature under the clock as
  "*name* *waarde*", for example "Hallo 14:05".
- **An alert by itself.** Put `melding` in the block while something is going on (`id`, `titel` up to 27 bytes, `icoon`,
  and optionally `kleur` and `geluid`; the names are in `schema/bolleos.json`). Bolle fetches the blocks every 2 minutes,
  also while driving, and the platform passes each alert on once: a new `id` (or, without `id`, a new title) is a new
  alert. This needs the rights `blokken:tonen` and `meldingen:sturen`. The template only does this when the setting
  `proefmelding` is on: in `dev`, set the settings to `{"proefmelding": true}`.
- **Menu → Apps** on Bolle is for managing only (Open, Connect, Remove); your content is not shown there.
- Only the main block reaches Bolle: the one with `hoofdscherm: true`, otherwise the first.

`dev` shows all of this on its page: the round screen (or the list), the home-screen line, the row in Menu → Apps,
what the assistant reads, and the alert, including whether the platform would send it now or has already sent it.
Remove `meldingen:sturen` and the setting `proefmelding` from the manifest when your app does not use alerts.

If a tool throws, the language model gets a short message (`Dat lukt nu niet (TypeError).`), never the stack. Platform
data, storage and OAuth go through `broker(ctx)`: see `sdk/typescript/README.md`.

## The copy of openbolle.ts

`src/openbolle.ts` is a copy of `sdk/typescript/src/openbolle.ts`, so the template works without an npm package. If you
improve something, do it in the source and copy it. `npm run kopie` tells you whether they are still equal.

## Reaching the internet

An app with the right `netwerk:uitgaand` reaches only the hosts in `netwerk.uitgaand`, through the platform's
outbound proxy. The platform sets `HTTPS_PROXY`; Node's `fetch` uses it only when `NODE_USE_ENV_PROXY=1` is set. The
Dockerfile of the TypeScript template sets it. If you write your own Dockerfile, keep that line: without it every
`fetch` to the outside fails on the platform, while it works on your own computer.
