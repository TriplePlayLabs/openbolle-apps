# Template: an app in Python

An app for Bolle with one tool and one block, both called `hallo`. The code file is still called `plugin.py` (and the
broker's callback API `/plugin/v1/...`); everything else says app.

```
app.yaml      the manifest: name, rights, tools, blocks, settings
plugin.py     your code: the tools, the block and the taps (Python 3, standard library only)
Dockerfile    runs plugin.py as a normal user, port 8080
```

## Getting started

```
npx github:jolynstudios/openbolle-apps dev          # run it, with Bolle in the browser
npx github:jolynstudios/openbolle-apps controleer   # schema and rules (--contract also starts it)
```

The names in `TOOLS` and `BLOKKEN` in `plugin.py` must be exactly the tools and blocks in the manifest.

## What Bolle shows

Your app never draws anything itself. It returns a block, and Bolle draws it in its own style. The helpers at the top
of `plugin.py` (`waarde`, `kaarten`, `vraag`, `lijst`, `knoppen`, `schermen`, `alarm`, `bericht`) build one:

```python
waarde("Hallo", "14:05", meter=58, regel="58% van de dag", knop=knop("Zeg hallo", "hallo", "ster"), blok="hallo",
       regels=["Het is 14:05", "58% van de dag is voorbij"])
```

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

A tool can also return an alert with its answer: `{"tekst": "...", "melding": alarm(...)}`.

Remove `meldingen:sturen` and the setting `proefmelding` from the manifest when your app does not use alerts, and
`vragen:stellen` (with the button) when it does not use taps.
