# Template: an app in TypeScript

The same as `sjabloon/mijnapp` (Python), but in TypeScript: an app for Bolle with one tool and one block, both called
`hallo`. The code file is still called `src/plugin.ts` (and the SDK function `maakPlugin`); everything else says app.

```
app.yaml               the manifest (runtime.taal: node)
src/plugin.ts          your code: the tools and the block
src/openbolle.ts       the server and the callback API (a copy of sdk/typescript; do not edit)
Dockerfile             builds with tsc, runs on node:22-alpine as a normal user, port 8080
controleer-kopie.mjs   checks that src/openbolle.ts still equals the source
```

## Getting started

The fastest way: `npx github:jolynstudios/openbolle-apps nieuw <your-id> --taal typescript`, then in that folder
`npx github:jolynstudios/openbolle-apps dev` (installs, builds and starts everything, with Bolle in the browser; with
`--bolle` also on your own Bolle over USB, in debug mode).
By hand:

1. Copy this folder to `apps/<your-id>/` and set `id` in `app.yaml` to the folder name.
2. Edit `app.yaml` and `src/plugin.ts`. The names in `tools: { ... }` must be exactly the tools in the manifest.
3. Build and start (Node 22 or newer):
   ```
   npm install
   npm run dev                       # tsc, then node dist/plugin.js on port 8080
   POORT=8081 npm start              # on another port
   ```
4. Try it, from the root of the repo:
   ```
   BROKER_URL=http://127.0.0.1:8000 npm start --prefix apps/<your-id> &
   python3 tools/testbroker.py apps/<your-id> hallo '{"naam": "Anna"}'
   python3 tools/controleer.py apps/<your-id>
   python3 tools/controleer.py --contract apps/<your-id>   # with Docker
   ```

## Tools and blocks

```ts
import { maakPlugin, waarde } from "./openbolle.js";

maakPlugin({
  tools: {
    hallo: (ctx, args) => `Hallo ${typeof args.naam === "string" ? args.naam : "daar"}!`,
  },
  blokken: {
    // id from the manifest; needs the right blokken:tonen
    hallo: (ctx) => waarde("Hallo", "14:05", { meter: 58, regel: "58% van de dag", knop: { tekst: "Zeg hallo", actie: "hallo" } }),
  },
  // a tap on Bolle; needs the right vragen:stellen
  actie: (ctx, a) => (a.actie === "hallo" ? "Hallo!" : "Onbekende actie"),
});
```

## What Bolle shows

Your app never draws anything itself. It returns a block (`Blok` in `openbolle.ts`), and Bolle draws it in its own
style. The helpers `waarde`, `kaarten`, `vraag`, `lijst`, `knoppen`, `schermen`, `alarm` and `bericht` in
`openbolle.ts` build one; see `sdk/typescript/README.md`.

- **Five kinds of screen** (`soort`), each a copy of a screen Bolle already has: `waarde` (a big value with up to two
  rings and one button, like the speed), `kaarten` (one card per page, like the news), `vraag` (yes or no), `lijst`
  (rows with a value or a switch, like the menu) and `knoppen` (2 to 4 wedges around the centre). Up to 4 screens in
  `schermen`; swipe between them. The limits are in the [openbolle-apps README](https://github.com/jolynstudios/openbolle-apps#what-bolle-shows); `dev` and
  `controleer --contract` warn when something does not fit.
- **Your colour.** `kleur` (`#RRGGBB`) for the ring, the buttons, the switches and the confirmation.
- **Taps.** A button, a switch or an answer reaches your `actie` (right `vragen:stellen`, never while driving). Return
  what Bolle shows big for a moment, up to 40 characters. The template's button "Zeg hallo" answers "Hallo!".
- **The voice assistant** reads up to 6 `regels`; they are not on the screen.
- **The home screen.** If the block has a `waarde`, it takes turns with the temperature under the clock as
  "*name* *waarde*", for example "Hallo 14:05".
- **Older Bolles** (BolleOS 1.1) only show `titel`, `waarde`, `meter` and `regels`.
- **An alert by itself.** Put `melding` in the block while something is going on: an alarm like a speed camera
  (`titel` up to 27 bytes, `icoon`, `kleur` only `info`, `ok`, `gevaar`, `ernstig`, `agenda` or `telefoon`, `geluid`),
  or a message like WhatsApp (`"vorm": "bericht"`, `titel` up to 23 bytes, `tekst`, your own colour). Bolle fetches the
  blocks every 2 minutes, also while driving, and the platform passes each alert on once: a new `id` (or, without `id`,
  a new title) is a new alert. This needs the rights `blokken:tonen` and `meldingen:sturen`. The template only does
  this when the setting `proefmelding` is on: in `dev`, set the settings to `{"proefmelding": true}`.
- **Menu → Apps** on Bolle is for managing only (Open, Connect, Remove); your content is not shown there.
- Only the main block reaches Bolle: the one with `hoofdscherm: true`, otherwise the first.

`dev` shows all of this on its page: every screen, the home-screen line, the row in Menu → Apps, what the assistant
reads, and the alert, including whether the platform would send it now or has already sent it. Tap a button there and
`dev` calls your `actie`.
Remove `meldingen:sturen` and the setting `proefmelding` from the manifest when your app does not use alerts, and
`vragen:stellen` (with the button) when it does not use taps.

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
