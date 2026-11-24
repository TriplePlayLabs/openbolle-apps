# openBolle plugins

Plugins for [Bolle](https://bolle.redlinewars.online), the round car buddy on your dashboard. A plugin gives Bolle new
things to answer ("Hey Bolle, waar kan ik snelladen?"), tiles and lists on the screen, and alerts with sound.

Anyone can make a plugin. A plugin reaches the openBolle store through a pull request on this repo; after the automatic
check and a review it goes live within minutes. You can also run your own store.

Bolle speaks Dutch for now, so manifests, tool descriptions and example sentences are in Dutch. The command names of the
CLI (`nieuw`, `dev`, `controleer`, `sleutel`, `onderteken`, `winkel`, `installeer`) and the field names in `plugin.yaml` are Dutch too.

## Two kinds of plugins

- **Server plugins** (this repo's `plugins/`) run on a platform. They answer questions through the voice assistant, show
  tiles, and can show an alert with one of BolleOS's sounds.
- **Accessory plugins** let Bolle work with an app you already have on your phone, over Bluetooth. An accessory plugin is
  a signed profile (a JSON file), with no code. See
  [Accessoireplugins](https://bolle.redlinewars.online/docs/plugins/accessoire) (Dutch).

The two kinds run in different places, so they stay two kinds: one is code in a sandbox that needs wifi, the other is
a profile on the device that works without it. What they share is the tooling: the same CLI makes, checks and tests
both, and a store can list both. A plugin is always one of the two, never both; a maker who needs both (alerts over
Bluetooth and questions over the internet, for the same car) publishes two plugins.

## How does a plugin talk to the voice assistant?

Not with fixed commands. In `tools` you describe, in plain language, what each tool does and when to use it. The voice
assistant gets those tools from the broker (only from plugins installed on that device) and the language model picks
the one that fits what someone asks. So write the description for the model: what does the tool return, and which
questions does it belong to. Also put a few sentences people can say in `voorbeelden`; they appear in the store, on the
permission screen on Bolle, and with the plugin.

To use platform data (charging points, traffic), ask for the right (`data:laadpalen`, `data:verkeer`) and fetch it
through the broker's callback API. openBolle's own *Verkeer* plugin works the same way.

## How a plugin runs

```
Bolle ──voice──▶ voice server ──▶ broker ──▶ your plugin (own container, gVisor, no internet)
                                     ▲              │
                                     └─callback API─┘  (data, storage; only with the right)
```

- Your plugin is a small HTTP server on port 8080 (`POST /mcp`, `GET /gezond`, and with tiles `POST /blok/<id>`), in any
  language. A tile returns `{"titel": "...", "waarde": "short, for the tile", "regels": ["...", "..."]}`.
- It runs **stateless** in its own container: read-only disk, no root, fixed memory and time limits, under
  [gVisor](https://gvisor.dev). It cannot reach the internet, other plugins or the platform, only the broker.
- Per call the broker sends only the context of **one installation**: a pseudonym (never the device or the user), the
  settings, and only with the right the location (rounded) or whether the car is driving.
- What you return goes to the language model as *data*, not as instructions, and is cut off at `max_tekens`.

## Make a plugin

You only need Node 22 or newer (and Python 3 if your plugin is in Python). Everything runs with `npx`, nothing to install:

```
npx github:jolynstudios/openbolle-plugins nieuw mijn-plugin                    # Python
npx github:jolynstudios/openbolle-plugins nieuw mijn-plugin --taal typescript  # or TypeScript
cd mijn-plugin
npx github:jolynstudios/openbolle-plugins dev          # run it, with Bolle in the browser
npx github:jolynstudios/openbolle-plugins controleer   # schema and rules
```

- `nieuw <id>` creates the folder `./<id>/` from the template (`sjabloon/mijnplugin` or `sjabloon/mijnplugin-ts`) and
  sets `id` and `naam` in `plugin.yaml`.
- `dev [folder]` starts your plugin with a test broker (storage in memory, sample data from `tools/voorbeelddata.json`)
  and a page, *Bolle in the browser*: call your tools with JSON arguments, see the answer and `isError`, see each tile
  as a round 466 px screen, and choose the location, whether the car is driving, and the settings. Location and driving
  are only passed on if your plugin has the right, as on the platform. Options: `--plek 52.09,5.12`, `--rijdt`,
  `--poort 4660`. Stop with Ctrl-C.
- **On your own Bolle.** Put Bolle in debug mode (Menu → Systeem → Debug) and connect it with a USB cable. Then `dev`
  runs your plugin *on the real device*: it appears first in Menu → Plugins with its tile, every tool answer goes to
  Bolle's messages, and an alert pops up on the screen with its sound. When Bolle wants a fresh tile it asks `dev` for
  one. Two ways:
  - in the page, under **Je eigen Bolle**: *Verbind je Bolle* (Web Serial, Chrome or Edge), then *Live meekijken* opens a
    window with Bolle's real screen (about one frame per 2 s); tap in it to tap on Bolle.
  - or `dev --bolle [port]` (Node talks to Bolle over USB; the port is found by itself on macOS and Linux). The page then
    shows the live screen of that Bolle too.

  This needs BolleOS 1.1.0 or newer. Without debug mode Bolle refuses (`DEV fout de debugstand staat uit`). Your plugin
  disappears from Bolle when you stop `dev` or restart Bolle; nothing is installed.
- The [simulator](https://bolle.redlinewars.online/simulator) on the openBolle site is the real BolleOS built for the
  browser. It connects to this `dev` server: choose **Je eigen plugin**, install your plugin on the screen and call your
  tools. Allow another site or port with `--site https://…`.
- `controleer [folder ...]` runs the same check as a pull request: schema and rules. With `--contract` it also starts
  the plugin (in Docker, or locally without Docker or with `--lokaal`) and compares `tools/list` and the tiles with the
  manifest.

Your plugin listens on port 8080, or on the port in `POORT` (which `dev` uses). The templates already do.

Then:

1. Edit `plugin.yaml` and the code (`plugin.py`, or `src/plugin.ts`). More about TypeScript is in
   [sjabloon/mijnplugin-ts](sjabloon/mijnplugin-ts/README.md).
2. Put the folder in `plugins/<your-id>/` of a fork of this repo and open a pull request. See
   [CONTRIBUTING.md](CONTRIBUTING.md).

Rather not use Node? Python works too, from a clone of this repo:

```
pip install pyyaml jsonschema
python3 tools/controleer.py plugins/<your-id>
python3 plugins/<your-id>/plugin.py &
python3 tools/testbroker.py plugins/<your-id> <tool> '{"arg": 1}' [--plek 52.37,4.89] [--rijdt]
python3 tools/controleer.py --contract plugins/<your-id>   # with Docker
```

## Rights

| Right | What the plugin may do |
|---|---|
| `spraak:tools` | offer voice tools to the assistant |
| `blokken:tonen` | a tile and a list on the screen (Menu → Plugins on Bolle) |
| `meldingen:sturen` | show an alert with its answer, with one of BolleOS's sounds: a tool returns `melding` (`titel`, `icoon`, `kleur`, `geluid`; the names are in `schema/bolleos.json`) |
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

## Plugins

| Plugin | What it does | Rights |
|---|---|---|
| [apk](plugins/apk) | When your car is due for its APK (Dutch MOT), car details and open recalls (RDW open data), with an alert when it is due | voice, tile, alerts, internet (RDW) |
| [audi](plugins/audi) | Range, fuel or battery, lock, doors and windows, charging and parking spot of your Audi, via myAudi (unofficial, read-only, TypeScript) | voice, tile, alerts, storage, internet (Audi) |
| [homey](plugins/homey) | Control your home from the car: lights, sockets, thermostat, flows (sign-in through OAuth) | voice, tile, internet (Athom) |
| [kilometers](plugins/kilometers) | Log business and private trips by voice, with totals per month and year: the Python example of storage | voice, tile, storage |
| [laadpalen](plugins/laadpalen) | Free charging points nearby (NDW) | voice, tile, location (100 m), driving status, charging data |
| [reisgids](plugins/reisgids) | What is there to see here, with a short story (Wikipedia): the example of a free service on the internet | voice, tile, location (1 km), internet (Wikipedia) |
| [tanken](plugins/tanken) | Nearest fuel stations with open/closed (OpenStreetMap) and the average Dutch pump price (CBS); no per-station prices | voice, tile, location (1 km), internet (OpenStreetMap, CBS) |
| [tesla](plugins/tesla) | Battery, range and charging of your Tesla, with your own app at Tesla (TypeScript) | voice, tile, storage, internet (Tesla) |
| [verkeer](plugins/verkeer) | Traffic jams, accidents and speed cameras (NDW, OpenStreetMap): the example of tools for the assistant | voice, tile, location (1 km), traffic data |
| [weer](plugins/weer) | Weather warnings for the road (slippery roads, gusts, fog, thunderstorms, heavy rain) and the weather at your destination (Open-Meteo) | voice, tile, alerts, location (1 km), internet (Open-Meteo) |

## Accessory plugins

```
npx github:jolynstudios/openbolle-plugins nieuw mijn-app --soort accessoire
cd mijn-app
npx github:jolynstudios/openbolle-plugins sleutel       # once: your key, and the code of your store
npx github:jolynstudios/openbolle-plugins controleer    # the profile, and the signature once there is one
npx github:jolynstudios/openbolle-plugins onderteken    # after every change to profiel.json
npx github:jolynstudios/openbolle-plugins winkel        # build winkel.json
npx github:jolynstudios/openbolle-plugins installeer    # over USB to your own Bolle
```

- `nieuw <id> --soort accessoire` creates a folder with an example `profiel.json` (reads the push notifications of
  one app), `plugin.yaml`, `winkel.yaml` and a manual. The Bluetooth service ids are generated, so two plugins never
  share one.
- `sleutel` creates your key once (`~/.openbolle/winkel-sleutel.pem`, ECDSA P-256) and writes `publiek.pem`. It prints
  the **code of your store** (for example `d2ec 24f7 9baf 873e`): the same code Bolle shows when someone adds your
  store. Never commit the secret key. If you lose it, everyone has to add your store again.
- `onderteken` writes `dist/profiel.json` (the profile without whitespace) and `dist/profiel.json.sig`. Those two go
  to Bolle. Another key location: `--sleutel <path>` or `BOLLE_SLEUTEL`.
- `controleer` knows the limits of BolleOS (16 rules, 4 words per rule, 8 ignore words, and so on), checks that
  `plugin.yaml` and the profile agree, and verifies the signature against the store's public key. The
  [simulator](https://bolle.redlinewars.online/simulator) reads the profile with the real BolleOS code; use it too.
- `installeer` puts the signed profile on a Bolle that trusts your store. `--zonder-handtekening` works on a Bolle in
  debug mode.
- Raise `versie` (in `profiel.json` and `plugin.yaml`) with every release. BolleOS never replaces a signed profile
  with a lower version from the same store, so nobody can roll a plugin back by editing a store's list.

## Your own store

A store is a `winkel.json` next to your plugins, on GitHub or on your own site. `winkel` builds it from `winkel.yaml`
and each `plugin.yaml` (in the folder itself, or in `plugins/<id>/`). People add your store on the Instellen page of
the openBolle site; Bolle shows the code of the key that signs it, and they decide whether to trust it. See
[Winkels](https://bolle.redlinewars.online/docs/plugins/winkels) (Dutch).

**One store, several repos.** One maker has one store, one address and one key, also when the plugins live in
different repos. List the other repos in `winkel.yaml`:

```yaml
naam: My plugins
sleutel: publiek.pem
bronnen:
  - repo: https://github.com/you/second-plugin
    tag: v1.0.0            # or commit: <full sha>; never a branch
  - repo: https://github.com/you/many-plugins
    tag: v2.1.0
    map: plugins/third     # when the plugin is not at the top of the repo
```

`winkel` fetches each repo at that tag, verifies every signature against the store's key, and copies only the files
the store needs into `plugins/<id>/`, next to `winkel.json`. Commit that folder in the store repo. The paths in
`winkel.json` stay relative, so the store works on every Bolle, including older ones. `winkel --controleer` only
checks that `winkel.json` is up to date (for CI).

## Contents

```
schema/plugin.schema.json   the manifest (version 1)
schema/bolleos.json         the icons, colours and sounds BolleOS knows (for alerts)
plugins/<id>/               approved plugins: plugin.yaml, code, Dockerfile
sjabloon/mijnplugin/        starting point for a new plugin (Python)
sjabloon/mijnplugin-ts/     starting point for a new plugin (TypeScript)
sjabloon/mijnaccessoire/    starting point for an accessory plugin (a profile, a store, a manual)
sdk/typescript/             helper for TypeScript: server and callback API, no dependencies
bin/, cli/                  npx github:jolynstudios/openbolle-plugins nieuw|dev|controleer|sleutel|onderteken|winkel|installeer (Node 22)
tools/controleer.py         schema, rules and contract (Python; the same rules as controleer in cli/)
tools/testbroker.py         run locally without the platform (Python)
tools/maak_winkel.py        builds winkel.json for this repo (Python; `winkel` in cli/ gives the same file)
```

## Licence

MIT, unless a plugin says otherwise in its own `plugin.yaml`.
