# Homey

An app for Bolle: control your **Homey Pro** by voice from the car: lights, sockets, the thermostat, flows and moods.
A lock, the alarm or the garage door only after you confirm, and never while driving. If a smoke, fire, carbon
monoxide, heat or water alarm goes off at home, Bolle tells you. (Technically it is a plugin: `app.yaml`, the `/blok`
and `/mcp` endpoints.)

Ask, for example: *"Doe de lampen in de woonkamer aan"*, *"Zet de verwarming op 20 graden"*,
*"Start de flow Bijna thuis"*, *"Is de voordeur op slot?"*

The user manual (Dutch) is in [handleiding.md](handleiding.md); the openBolle site shows it as the app's page.

## On Bolle

The app's screen shows the temperature at home large (from the thermostat), and first what needs attention:

```json
{"titel": "Homey van Sam", "waarde": "20,5°",
 "regels": ["Achterdeur: niet op slot", "Garage: open", "2 lampen aan", "Verwarming op 21°"]}
```

Without a thermostat the value is the number of lights on (*2 lampen*); with nothing to show large, the screen is a
list. The title is your Homey's name, cut to 16 characters. Not connected yet: no value, and the lines say
*Koppel eerst: Menu > Apps*.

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
