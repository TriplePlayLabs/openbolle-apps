# Template: an app in Python

An app for Bolle with one tool and one block, both called `hallo`. The code file is still called `plugin.py` (and the
broker's callback API `/plugin/v1/...`); everything else says app.

```
app.yaml      the manifest: name, rights, tools, blocks, settings
plugin.py     your code: the tools and the block (Python 3, standard library only)
Dockerfile    runs plugin.py as a normal user, port 8080
```

## Getting started

```
npx github:jolynstudios/openbolle-apps dev          # run it, with Bolle in the browser
npx github:jolynstudios/openbolle-apps controleer   # schema and rules (--contract also starts it)
```

The names in `TOOLS` and `BLOKKEN` in `plugin.py` must be exactly the tools and blocks in the manifest.

## What Bolle shows

Your app never draws anything itself. It returns a block, and Bolle draws it in its own style:

```json
{"titel": "Hallo", "waarde": "14:05", "meter": 58, "regels": ["58% van de dag is voorbij", "Dit is het blok van je app"]}
```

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

A tool can also return an alert with its answer: `{"tekst": "...", "melding": {"titel": ..., "icoon": ...}}`.

Remove `meldingen:sturen` and the setting `proefmelding` from the manifest when your app does not use alerts.
