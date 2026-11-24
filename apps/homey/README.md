# Homey

An app for Bolle: control your **Homey Pro** by voice from the car: lights, sockets, the thermostat, flows and moods.
A lock, the alarm or the garage door only after you confirm, and never while driving. If a smoke, fire, carbon
monoxide, heat or water alarm goes off at home, Bolle tells you.

Ask, for example: *"Doe de lampen in de woonkamer aan"*, *"Zet de verwarming op 20 graden"*,
*"Start de flow Bijna thuis"*, *"Is de voordeur op slot?"*

The user manual (Dutch) is in [handleiding.md](handleiding.md); the openBolle site shows it as the app's page.

## On Bolle

Since 1.2.0 the app has up to four screens (BolleOS 1.2):

1. **A question** when a garage door is open: *Garage staat open. Dicht doen?* "Dicht" closes it.
2. **A list** of your favourite devices in the Homey app (without favourites: your lights and sockets), up to six.
   Lights and sockets get a switch; locks, the garage door and sensors show their state.
3. **Buttons** for your favourite flows (two to four); without favourite flows, your moods if you have two to four.
4. **The temperature** at home large (from the thermostat); without a thermostat the number of lights on
   (*2 lampen*). This is also the value on the home screen.

```json
{"titel": "Homey van Sam", "waarde": "20,5°", "blok": "huis",
 "regels": ["Achterdeur: niet op slot", "Garage: open", "2 lampen aan", "Verwarming op 21°"],
 "schermen": [
   {"soort": "vraag", "titel": "Garage", "vraag": {"tekst": "Garage staat open. Dicht doen?", "uitleg": "Garagedeur",
                                                  "ja": "Dicht", "nee": "Laat", "actie": "g-3f2a9c"}},
   {"soort": "lijst", "titel": "Thuis", "rijen": [{"tekst": "Plafond", "pictogram": "lamp", "aan": true, "actie": "s-81bd04"},
                                                {"tekst": "Voordeur", "pictogram": "slot", "waarde": "op slot"}]},
   {"soort": "knoppen", "titel": "Sferen", "knoppen": [{"tekst": "Avond", "pictogram": "lamp", "actie": "m-c7e1"},
                                                      {"tekst": "Ochtend", "pictogram": "lamp", "actie": "m-a210"}]},
   {"soort": "waarde", "titel": "Homey van Sam", "waarde": "20,5°", "regel": "Verwarming op 21°"}]}
```

A tap does exactly what the tools do (`bedien`, `beveiliging`, `flow_starten`, `sfeer`) and needs the right
`vragen:stellen`; it never works while driving. The voice assistant reads the lines, the most urgent first. The title
is your Homey's name, cut to 16 characters. Not connected yet: a card says *Nog niet gekoppeld*. An older Bolle
(BolleOS 1.1) shows the value and the lines.

The favourites come from your Homey account (`users/user/me`). If Athom does not give them to the app, it uses your
lights and sockets and your moods.

**Alert by itself** (right `meldingen:sturen`, new in 1.1.0): while a device reports `alarm_fire`, `alarm_smoke`,
`alarm_co`, `alarm_heat` or `alarm_water`, the block carries a `melding` (the most serious first, e.g.
*Rookmelder thuis gaat af*, `id` = capability and device), and the platform passes it to Bolle once. The device list
is at most 30 seconds old and Bolle asks every two minutes, so it can take a few minutes. It does not replace a real
alarm system.

## For app builders

This is the reference app for OAuth. The manifest describes the provider (`oauth`), the broker handles sign-in and
refreshing, and the app fetches a short-lived token per call (`GET /plugin/v1/oauth/token`). It can reach only
`api.athom.com` and your own Homey (`*.homeypro.net`), through the platform's outbound proxy.

Your password goes to Athom only. openBolle stores just the token, encrypted, and deletes it when you remove the app.

Tests without network: `python3 -m unittest discover -s test` (the screen and the alert).
