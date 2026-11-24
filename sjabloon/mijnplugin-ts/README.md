# Template: a plugin in TypeScript

The same as `sjabloon/mijnplugin` (Python), but in TypeScript: one tool and one tile, both called `hallo`.

```
plugin.yaml            the manifest (runtime.taal: node)
src/plugin.ts          your code: the tools and tiles
src/openbolle.ts       the server and the callback API (a copy of sdk/typescript; do not edit)
Dockerfile             builds with tsc, runs on node:22-alpine as a normal user, port 8080
controleer-kopie.mjs   checks that src/openbolle.ts still equals the source
```

## Getting started

The fastest way: `npx github:jolynstudios/openbolle-plugins nieuw <your-id> --taal typescript`, then in that folder
`npx github:jolynstudios/openbolle-plugins dev` (installs, builds and starts everything, with Bolle in the browser; with `--bolle` also on your own Bolle over USB, in debug mode).
By hand:

1. Copy this folder to `plugins/<your-id>/` and set `id` in `plugin.yaml` to the folder name.
2. Edit `plugin.yaml` and `src/plugin.ts`. The names in `tools: { ... }` must be exactly the tools in the manifest.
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

## Tools and tiles

```ts
import { maakPlugin, broker } from "./openbolle.js";

maakPlugin({
  tools: {
    hallo: (ctx, args) => `Hallo ${typeof args.naam === "string" ? args.naam : "daar"}!`,
  },
  blokken: {
    // id from plugin.yaml; needs the right blokken:tonen
    hallo: (ctx) => ({ titel: "Hallo", waarde: "hoi", regels: ["Eerste regel", "Tweede regel"] }),
  },
});
```

If a tool throws, the language model gets a short message (`Dat lukt nu niet (TypeError).`), never the stack. Platform
data, storage and OAuth go through `broker(ctx)`: see `sdk/typescript/README.md`.

## The copy of openbolle.ts

`src/openbolle.ts` is a copy of `sdk/typescript/src/openbolle.ts`, so the template works without an npm package. If you
improve something, do it in the source and copy it. `npm run kopie` tells you whether they are still equal.

## Reaching the internet

A plugin with the right `netwerk:uitgaand` reaches only the hosts in `netwerk.uitgaand`, through the platform's
outbound proxy. The platform sets `HTTPS_PROXY`; Node's `fetch` uses it only when `NODE_USE_ENV_PROXY=1` is set. The
Dockerfile of the TypeScript template sets it. If you write your own Dockerfile, keep that line: without it every
`fetch` to the outside fails on the platform, while it works on your own computer.
