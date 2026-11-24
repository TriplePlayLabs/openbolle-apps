# openBolle apps

Apps for [Bolle](https://bolle.redlinewars.online), the round car buddy on your dashboard. An app gives Bolle new
things to answer ("Hey Bolle, waar kan ik snelladen?"), its own screen, a line on the home screen, and alerts with sound.

A few technical names still say *plugin*, on purpose: the broker's callback API (`/plugin/v1/...`), the code files of
the apps and templates (`plugin.py`, `src/plugin.ts`, `maakPlugin` in the SDK) and the list `plugins` in `winkel.json`
(that is what Bolle reads). The CLI and the platform still read the old manifest name `plugin.yaml` and the old folder
`plugins/`, so nothing made before the rename breaks.

Anyone can make an app. An app reaches the openBolle store through a pull request on this repo; after the automatic
check and a review it goes live within minutes. You can also run your own store.

Bolle speaks Dutch for now, so manifests, tool descriptions and example sentences are in Dutch. The command names of the
CLI (`nieuw`, `dev`, `controleer`, `sleutel`, `onderteken`, `winkel`, `installeer`) and the field names in `app.yaml` are Dutch too.

## Two kinds of apps

- **Apps** (this repo's `apps/`) run on a platform. They answer questions through the voice assistant, have their
  own screen on Bolle, and can show an alert with one of BolleOS's sounds.
- **Accessory apps** let Bolle work with an app you already have on your phone, over Bluetooth. An accessory app is
  a signed profile (a JSON file), with no code. See
  [Accessoire-apps](https://bolle.redlinewars.online/docs/plugins/accessoire) (Dutch).

The two kinds run in different places, so they stay two kinds: one is code in a sandbox that needs wifi, the other is
a profile on the device that works without it. What they share is the tooling: the same CLI makes, checks and tests
both, and a store can list both. An app is always one of the two, never both; a maker who needs both (alerts over
Bluetooth and questions over the internet, for the same car) publishes two apps.

## How does an app talk to the voice assistant?

Not with fixed commands. In `tools` you describe, in plain language, what each tool does and when to use it. The voice
assistant gets those tools from the broker (only from apps installed on that device) and the language model picks
the one that fits what someone asks. So write the description for the model: what does the tool return, and which
questions does it belong to. Also put a few sentences people can say in `voorbeelden`; they appear in the store, on the
permission screen on Bolle, and with the app.

To use platform data (charging points, traffic), ask for the right (`data:laadpalen`, `data:verkeer`) and fetch it
through the broker's callback API. Traffic, weather, fuel, charging and own-car queries are built into Bolle; see [Reisgids](apps/reisgids) for an example of assistant tools.

## How an app runs

```
Bolle ──voice──▶ voice server ──▶ broker ──▶ your app (own container, gVisor, no internet)
                                     ▲              │
                                     └─callback API─┘  (data, storage; only with the right)
```

- Your app is a small HTTP server on port 8080 (`POST /mcp`, `GET /gezond`, and with a block `POST /blok/<id>`), in any
  language. A block returns `{"titel": "...", "waarde": "short", "meter": 78, "regels": ["...", "..."]}`; see
  [What Bolle shows](#what-bolle-shows).
- It runs **stateless** in its own container: read-only disk, no root, fixed memory and time limits, under
  [gVisor](https://gvisor.dev). It cannot reach the internet, other apps or the platform, only the broker.
- Per call the broker sends only the context of **one installation**: a pseudonym (never the device or the user), the
  settings, and only with the right the location (rounded) or whether the car is driving.
- What you return goes to the language model as *data*, not as instructions, and is cut off at `max_tekens`.

## What Bolle shows

An app never draws anything itself. It returns a block, and Bolle draws it in its own style (BolleOS 1.1.7):

```json
{"titel": "Accu", "waarde": "78%", "meter": 78, "regels": ["312 km bereik", "Laadt met 11 kW", "Op slot"],
 "melding": {"id": "laden-klaar-1732451200", "titel": "Klaar met laden", "icoon": "bolt", "kleur": "ok", "geluid": "SFX_MSG"}}
```

- **The app's own screen**: the logo at the top, `titel` small (up to 16 characters), `waarde` big in the middle (about
  10 characters), `meter` (0 to 100, optional) as a 270° ring along the edge, and up to 3 `regels`, one line each. The
  voice assistant reads up to 6 lines.
- **A list**: without `waarde` and `meter`, the screen is a list of up to 5 lines.
- **The home screen**: the `waarde` takes turns with the temperature under the clock as "*name* *waarde*".
- **An alert by itself**: `melding` in the block (rights `blokken:tonen` and `meldingen:sturen`). Bolle fetches the
  blocks every 2 minutes, also while driving; the platform passes each alert (per `id`, otherwise per `titel`) on once.
- **Menu → Apps** on Bolle is for managing only: Open, Connect, Remove.
- Only the main block reaches Bolle: the one with `hoofdscherm: true`, otherwise the first.

The templates show all of this; see [sjabloon/mijnapp](sjabloon/mijnapp/README.md).

## Make an app

You only need Node 22 or newer (and Python 3 if your app is in Python). Everything runs with `npx`, nothing to install:

```
npx github:jolynstudios/openbolle-apps nieuw mijn-app                    # Python
npx github:jolynstudios/openbolle-apps nieuw mijn-app --taal typescript  # or TypeScript
cd mijn-app
npx github:jolynstudios/openbolle-apps dev          # run it, with Bolle in the browser
npx github:jolynstudios/openbolle-apps controleer   # schema and rules
```

- `nieuw <id>` creates the folder `./<id>/` from the template (`sjabloon/mijnapp` or `sjabloon/mijnapp-ts`) and
  sets `id` and `naam` in the manifest. The template's block has a short value, a meter, lines, and (with the setting
  `proefmelding` on) an alert by itself.
- `dev [folder]` starts your app with a test broker (storage in memory, sample data from `tools/voorbeelddata.json`)
  and a page, *Bolle in the browser*: call your tools with JSON arguments and see the answer and `isError`. For the
  block it shows what Bolle shows: the round screen (or the list), the line on the home screen, the row in Menu → Apps,
  what the assistant reads, and the alert, with whether the platform sends it now or already did. The test broker
  does what the real one does: it shortens the block, applies `rijden` while driving, sends an alert from the main
  block once per `id`, and checks the rights. `GET /api/v1/apps` on the dev server returns the list item as Bolle
  gets it (the old `/api/v1/plugins` works too). Choose the location, whether the car is driving, and the settings;
  location and driving are only passed on if your app has the right, as on the platform. Options: `--plek 52.09,5.12`,
  `--rijdt`, `--poort 4660`. Stop with Ctrl-C.
- **On your own Bolle.** Put Bolle in debug mode (Menu → Systeem → Debug) and connect it with a USB cable. Then `dev`
  runs your app *on the real device*: it appears first in Menu → Apps, its screen shows your block, every tool answer
  goes to Bolle's messages, and an alert pops up on the screen with its sound (an alert from the block once, as on the
  platform). When Bolle wants a fresh block it asks `dev` for one. Two ways:
  - in the page, under **Je eigen Bolle**: *Verbind je Bolle* (Web Serial, Chrome or Edge), then *Live meekijken* opens a
    window with Bolle's real screen (about one frame per 2 s); tap in it to tap on Bolle.
  - or `dev --bolle [port]` (Node talks to Bolle over USB; the port is found by itself on macOS and Linux). The page then
    shows the live screen of that Bolle too.

  This needs BolleOS 1.1.0 or newer. Without debug mode Bolle refuses (`DEV fout de debugstand staat uit`). Your app
  disappears from Bolle when you stop `dev` or restart Bolle; nothing is installed.
- The [simulator](https://bolle.redlinewars.online/simulator) on the openBolle site is the real BolleOS built for the
  browser. It connects to this `dev` server: choose **Je eigen app**, install your app on the screen and call your
  tools. Allow another site or port with `--site https://…`.
- `controleer [folder ...]` runs the same check as a pull request: schema and rules. It also warns, without failing,
  about icon, colour or sound names in an alert that BolleOS does not know, and about an alert without the right
  `meldingen:sturen`. With `--contract` it also starts the app (in Docker, or locally without Docker or with
  `--lokaal`), compares `tools/list` and the blocks with the manifest, and warns about what each block returns: a
  `waarde` or `titel` that is too long, more than 3 lines with a value (5 in a list), a meter outside 0 to 100, or an
  alert the broker would drop.

Your app listens on port 8080, or on the port in `POORT` (which `dev` uses). The templates already do.

Then:

1. Edit `app.yaml` and the code (`plugin.py`, or `src/plugin.ts`). More about TypeScript is in
   [sjabloon/mijnapp-ts](sjabloon/mijnapp-ts/README.md).
2. Put the folder in `apps/<your-id>/` of a fork of this repo and open a pull request. See
   [CONTRIBUTING.md](CONTRIBUTING.md).

Rather not use Node? Python works too, from a clone of this repo:

```
pip install pyyaml jsonschema
python3 tools/controleer.py apps/<your-id>
python3 apps/<your-id>/plugin.py &
python3 tools/testbroker.py apps/<your-id> <tool> '{"arg": 1}' [--plek 52.37,4.89] [--rijdt]
python3 tools/controleer.py --contract apps/<your-id>   # with Docker
```

## Rights

| Right | What the app may do |
|---|---|
| `spraak:tools` | offer voice tools to the assistant |
| `blokken:tonen` | a block: the app's own screen (or a list) and the line on the home screen |
| `meldingen:sturen` | show an alert with one of BolleOS's sounds: a tool returns `melding` with its answer, or the block carries one by itself (`titel`, `icoon`, `kleur`, `geluid`, and in a block `id`; the names are in `schema/bolleos.json`) |
| `opslag:klein` | remember a few KB per installation (`runtime.opslag_kb`) |
| `rit:status` | know *whether* the car is driving (no speed, no location) |
| `locatie:afgerond` | location to about 1 km, only during a question |
| `locatie:precies` | location to about 100 m, only during a question (only with a good reason) |
| `data:laadpalen` | the platform's charging points (NDW open data) |
| `data:verkeer` | the platform's traffic jams, incidents and speed cameras (NDW, OpenStreetMap) |
| `netwerk:uitgaand` | through the outbound proxy to the hosts in `netwerk.uitgaand` (only `host:443`; every host is reviewed) |

Actions with consequences in the real world (a lock, an alarm, a garage door, a payment) must have `bevestigen: true`:
the broker then does not run the first call but lets the assistant ask first. With `rijden: false` a tool cannot be used
while driving.

## Apps

| App | What it does | Rights |
|---|---|---|
| [audi](apps/audi) | Range, fuel or battery, lock, doors and windows, charging and parking spot of your Audi, via myAudi (unofficial, read-only, TypeScript) | voice, tile, alerts, storage, internet (Audi) |
| [homey](apps/homey) | Control your home from the car: lights, sockets, thermostat, flows (sign-in through OAuth) | voice, tile, internet (Athom) |
| [kilometers](apps/kilometers) | Log business and private trips by voice, with totals per month and year: the Python example of storage | voice, tile, storage |
| [reisgids](apps/reisgids) | What is there to see here, with a short story (Wikipedia): the example of a free service on the internet | voice, tile, location (1 km), internet (Wikipedia) |
| [tesla](apps/tesla) | Battery, range and charging of your Tesla, with your own app at Tesla (TypeScript) | voice, tile, storage, internet (Tesla) |

## Accessory apps

```
npx github:jolynstudios/openbolle-apps nieuw mijn-app --soort accessoire
cd mijn-app
npx github:jolynstudios/openbolle-apps sleutel       # once: your key, and the code of your store
npx github:jolynstudios/openbolle-apps controleer    # the profile, and the signature once there is one
npx github:jolynstudios/openbolle-apps onderteken    # after every change to profiel.json
npx github:jolynstudios/openbolle-apps winkel        # build winkel.json
npx github:jolynstudios/openbolle-apps installeer    # over USB to your own Bolle
```

- `nieuw <id> --soort accessoire` creates a folder with an example `profiel.json` (reads the push notifications of
  one app), `app.yaml`, `winkel.yaml` and a manual. The Bluetooth service ids are generated, so two apps never
  share one.
- `sleutel` creates your key once (`~/.openbolle/winkel-sleutel.pem`, ECDSA P-256) and writes `publiek.pem`. It prints
  the **code of your store** (for example `d2ec 24f7 9baf 873e`): the same code Bolle shows when someone adds your
  store. Never commit the secret key. If you lose it, everyone has to add your store again.
- `onderteken` writes `dist/profiel.json` (the profile without whitespace) and `dist/profiel.json.sig`. Those two go
  to Bolle. Another key location: `--sleutel <path>` or `BOLLE_SLEUTEL`.
- `controleer` knows the limits of BolleOS (16 rules, 4 words per rule, 8 ignore words, and so on), checks that
  `app.yaml` and the profile agree, and verifies the signature against the store's public key. The
  [simulator](https://bolle.redlinewars.online/simulator) reads the profile with the real BolleOS code; use it too.
- `installeer` puts the signed profile on a Bolle that trusts your store. `--zonder-handtekening` works on a Bolle in
  debug mode.
- Raise `versie` (in `profiel.json` and `app.yaml`) with every release. BolleOS never replaces a signed profile
  with a lower version from the same store, so nobody can roll an app back by editing a store's list.

## Your own store

A store is a `winkel.json` next to your apps, on GitHub or on your own site. `winkel` builds it from `winkel.yaml`
and each `app.yaml` (in the folder itself, or in `apps/<id>/`; the old `plugin.yaml` and `plugins/<id>/` work too).
People add your store on the Instellen page of the openBolle site; Bolle shows the code of the key that signs it, and
they decide whether to trust it. See [Winkels](https://bolle.redlinewars.online/docs/plugins/winkels) (Dutch).

**One store, several repos.** One maker has one store, one address and one key, also when the apps live in
different repos. List the other repos in `winkel.yaml`:

```yaml
naam: My apps
sleutel: publiek.pem
bronnen:
  - repo: https://github.com/you/second-app
    tag: v1.0.0            # or commit: <full sha>; never a branch
  - repo: https://github.com/you/many-apps
    tag: v2.1.0
    map: apps/third        # when the app is not at the top of the repo
```

`winkel` fetches each repo at that tag, verifies every signature against the store's key, and copies only the files
the store needs into `apps/<id>/`, next to `winkel.json` (into `plugins/<id>/` if your store already has that folder
and no `apps/`). Commit that folder in the store repo. The paths in
`winkel.json` stay relative, so the store works on every Bolle, including older ones. `winkel --controleer` only
checks that `winkel.json` is up to date (for CI).

## Contents

```
schema/app.schema.json      the manifest, app.yaml (version 1)
schema/bolleos.json         the icons, colours and sounds BolleOS knows (for alerts)
apps/<id>/                  approved apps: the manifest, code, Dockerfile
sjabloon/mijnapp/           starting point for a new app (Python)
sjabloon/mijnapp-ts/        starting point for a new app (TypeScript)
sjabloon/mijnaccessoire/    starting point for an accessory app (a profile, a store, a manual)
sdk/typescript/             helper for TypeScript: server and callback API, no dependencies
bin/, cli/                  npx github:jolynstudios/openbolle-apps nieuw|dev|controleer|sleutel|onderteken|winkel|installeer (Node 22)
tools/controleer.py         schema, rules and contract (Python; the same rules as controleer in cli/)
tools/testbroker.py         run locally without the platform (Python)
tools/maak_winkel.py        builds winkel.json for this repo (Python; `winkel` in cli/ gives the same file)
```

## Licence

MIT, unless an app says otherwise in its own manifest.
