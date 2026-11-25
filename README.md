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

- Your app is a small HTTP server on port 8080 (`POST /mcp`, `GET /gezond`, with a block `POST /blok/<id>`, and with
  the right `vragen:stellen` `POST /actie`), in any language. A block returns one of five kinds of screen, for example
  `{"soort": "waarde", "titel": "Tesla", "waarde": "78%", "meter": 78, "regel": "312 km bereik"}`; see
  [What Bolle shows](#what-bolle-shows).
- It runs **stateless** in its own container: read-only disk, no root, fixed memory and time limits, under
  [gVisor](https://gvisor.dev). It cannot reach the internet, other apps or the platform, only the broker.
- Per call the broker sends only the context of **one installation**: a pseudonym (never the device or the user), the
  settings, and only with the right the location (rounded) or whether the car is driving.
- What you return goes to the language model as *data*, not as instructions, and is cut off at `max_tekens`.

## What Bolle shows

An app never draws anything itself. It returns a block, and Bolle draws it in its own style. Since BolleOS 1.2 a block
is one of five kinds of screen (`soort`), each a copy of a screen Bolle already has:

| `soort` | Looks like | Fields (limits in characters) |
|---|---|---|
| `waarde` | the speed | `waarde` big (8 for a number, else 10), `eenheid` (10) under it, `regel` (24), `meter` and `meter2` (0 to 100) as an outer and inner ring, one `knop` |
| `kaarten` | the news | `kaarten`: up to 8, one per page (swipe): `titel` (60), `tekst` (70), `bron` (24), one `knop` each |
| `vraag` | "Nog er?" | `vraag`: `tekst` and `uitleg` (60), `ja` and `nee` (10), `actie` |
| `lijst` | the menu | `rijen`: up to 6, `tekst` (24, or 10 next to a switch), `waarde` (10), `pictogram`, `aan` (a switch) and `actie` |
| `knoppen` | the pet's care screen | `knoppen`: 2 to 4 wedges around the centre, `tekst` (10), `pictogram`, `actie` |

```json
{"blok": "accu", "kleur": "#E31937",
 "titel": "Tesla", "waarde": "78%", "meter": 78, "regels": ["312 km bereik", "Laadt met 11 kW", "Op slot"],
 "schermen": [
   {"soort": "waarde", "titel": "Tesla", "waarde": "78%", "meter": 78, "regel": "312 km bereik"},
   {"soort": "knoppen", "titel": "Tesla", "knoppen": [{"tekst": "Ververs", "actie": "ververs", "pictogram": "klok"},
                                                    {"tekst": "Wekken", "actie": "wekken", "pictogram": "auto"}]}],
 "melding": {"vorm": "alarm", "id": "laden-klaar-1732451200", "titel": "Tesla klaar met laden", "icoon": "bolt", "kleur": "ok", "geluid": "SFX_MSG"}}
```

- **One screen or several**: put the fields of one kind at the top level, or up to 4 screens in `schermen` (swipe
  between them). `blok`, `kleur`, `regels` and `melding` belong to the block, not to a screen.
- **Your colour**: `kleur` (`#RRGGBB`) colours the ring, the yes half, the buttons, the switches, the dots and the
  confirmation. Without it Bolle uses its own orange.
- **Without `soort`** Bolle guesses: a `vraag`, then `knoppen`, `rijen`, `kaarten`, then a `waarde` or `meter`;
  otherwise the `regels` become cards. A screen without content (no cards, no value) is skipped.
- **Pictograms** are names from `$defs.pictogram` in [schema/app.schema.json](schema/app.schema.json) (`lamp`,
  `slot`, `bliksem`, ...). An `actie` is `a-z`, `0-9` and `-`, up to 32 characters.
- **The voice assistant** reads up to 6 `regels`; they are not on the screen.
- **The home screen**: the `waarde` takes turns with the temperature under the clock as "*name* *waarde*". With
  `schermen` and no top-level `waarde`, the platform takes it from the first `waarde` screen.
- **Older Bolles** (BolleOS 1.1) only read `titel`, `waarde`, `meter` and `regels` (up to 3 lines under the value, or a
  list of 5 without a value). Keep those at the top level as well if you want them to show something.
- **Where people open it**: the **Apps** launcher (the fixed top slot of *Kiezen*) lists Bolle's own features and your
  apps; one tap opens your app's screen. **Menu → Apps** on Bolle is for managing only: Open, Connect, Remove. Only the
  main block reaches Bolle: the one with `hoofdscherm: true`, otherwise the first.

### Taps: `POST /actie`

A button, a switch or an answer to a question reaches your app (right `vragen:stellen`) as
`POST /actie` with `{"blok": "accu", "actie": "wekken", "antwoord": "ja" | "nee" | "tik" | "aan" | "uit", "context": {...}}`.
Answer with `{"tekst": "Tesla wordt wakker"}` (up to 40 characters, Bolle shows it big for a moment) and optionally a
`melding`. Never while driving: the platform refuses that itself (Bolle shows "Kan alleen als je stilstaat"). Only offer
what your app can really do.

### Alerts

`melding` in the block (rights `blokken:tonen` and `meldingen:sturen`) is an alert by itself: Bolle fetches the blocks
every 2 minutes, also while driving, and the platform passes each alert (per `id`, otherwise per `titel`) on once.
There are two forms:

- `"vorm": "alarm"` (the default), like a speed camera: `titel` (27 bytes), `icoon` (a BolleOS icon or a pictogram
  name), `geluid`, and `kleur` only one of `info`, `ok`, `gevaar`, `ernstig`, `agenda`, `telefoon`. Any other colour
  and the platform drops the alert. A tool's alert is always an alarm.
- `"vorm": "bericht"`, like a WhatsApp message: a bar at the bottom with your app's name and `titel` (23 bytes), a
  `tekst` (70), an own `kleur` (`#RRGGBB`); afterwards it is in Berichten.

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
  sets `id` and `naam` in the manifest. The template's block is a `waarde` screen with a ring and a button that
  answers on `POST /actie`, and (with the setting `proefmelding` on) an alert by itself.
- `dev [folder]` starts your app with a test broker (storage in memory, sample data from `tools/voorbeelddata.json`)
  and a page, *Bolle in the browser*: call your tools with JSON arguments and see the answer and `isError`. For the
  block it shows what Bolle shows: every screen of every kind (swipe with the dots), the line on the home screen, the
  row in Menu → Apps, what the assistant reads, and the alert or message, with whether the platform sends it now or
  already did. Tap a button, a switch or an answer and `dev` calls your `POST /actie` as the platform would (refused
  while driving or without `vragen:stellen`) and shows the answer. The test broker
  does what the real one does: it shortens the block, applies `rijden` while driving, sends an alert from the main
  block once per `id`, and checks the rights. `GET /api/v1/apps` on the dev server returns the list item as Bolle
  gets it (the old `/api/v1/plugins` works too). Choose the location, whether the car is driving, and the settings;
  location and driving are only passed on if your app has the right, as on the platform. Options: `--plek 52.09,5.12`,
  `--rijdt`, `--poort 4660`. Stop with Ctrl-C.
- **On your own Bolle.** Put Bolle in debug mode (Menu → Systeem → Debug) and connect it with a USB cable. Then `dev`
  runs your app *on the real device*: it appears first among the apps (in the Apps launcher and in Menu → Apps), its screen shows your block, every tool answer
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
  field over its limit (see the table above), an unknown `soort` or pictogram, a bad `actie`, too many cards, rows,
  buttons or screens, a meter outside 0 to 100, buttons or switches without the right `vragen:stellen`, or an alert
  the broker would drop.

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
| `meldingen:sturen` | show an alert with one of BolleOS's sounds: a tool returns `melding` with its answer, or the block carries one by itself (an alarm or a message, see [Alerts](#alerts); the names are in `schema/bolleos.json`) |
| `vragen:stellen` | ask you something on Bolle's screen and pass your answer on to the app: buttons, switches and yes/no questions reach `POST /actie` (never while driving) |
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
| [homey](apps/homey) | Control your home from the car: lights, sockets, thermostat, flows; your favourite devices as switches on the screen (sign-in through OAuth) | voice, tile, alerts, questions, internet (Athom) |
| [kilometers](apps/kilometers) | Log business and private trips by voice, with totals per month and year: the Python example of storage | voice, tile, storage |
| [reisgids](apps/reisgids) | What is there to see here, with a short story (Wikipedia): the example of a free service on the internet | voice, tile, location (1 km), internet (Wikipedia) |
| [tesla](apps/tesla) | Battery, range and charging of your Tesla, with your own app at Tesla (TypeScript) | voice, tile, alerts, storage, questions, internet (Tesla) |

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
