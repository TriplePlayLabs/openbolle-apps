# Proefpunten (example: places on the map)

An example app for the rights `kaart:punten` and `kaart:waarschuwen`. It puts five made-up test places around each anchor: a check (`controle`), a hazard (`gevaar`), a closure (`afsluiting`), a parking spot (`parkeren`) and a plain place (`plek`). Bolle can warn for the first three. Nothing here is real data. Use it to try the map, the warning and the question "Staat het er nog?".

## How places work

The broker calls `POST /punten` with one grid cell of 0.05 degrees (about 5 km) and the area around it:

```json
{"context": {"plugin": "voorbeeld-punten", "taal": "nl", "verzoek_id": "…"},
 "vak": {"lat": 52.05, "lon": 5.1, "graden": 0.05},
 "gebied": {"zuid": 52.0, "west": 5.05, "noord": 52.15, "oost": 5.2}}
```

The app never learns who asked or where that person is. The broker keeps the answer per cell and shares it with every user of the app. Answer with:

```json
{"punten": [{"id": "con-52091-5121", "lat": 52.09609, "lon": 5.1214, "soort": "controle",
             "titel": "Controle", "tekst": "Proef bij Utrecht", "richting": 180, "geldig_s": 1800}]}
```

Rules the broker applies to every answer:

- `id`: 1 to 24 characters from `A-Z a-z 0-9 _ . -`, stable for the same place.
- `soort`: one of the kinds listed in `punten.soorten` in `app.yaml`.
- `lat` and `lon` in degrees, inside `gebied`. Places outside it are dropped.
- `geldig_s` is required: how many seconds the place stays valid, at most 86400.
- `titel` up to 20 characters, `tekst` up to 70. `richting` (0 to 359) is optional.
- At most 50 places per cell. An answer over 64 KB is dropped whole.
- openBolle chooses colour, icon, sound and the moment of the warning. Extra fields are ignored.

With `punten.antwoorden: true` the app receives `POST /punten/antwoord` with `{"id": "…", "antwoord": "ja"}` or `"nee"` when a user who agreed to share it answers "Staat het er nog?". Nothing about the user comes with it.

## Change the test places

Edit `plekken.json`. Each anchor gets the five places around it. With `"overal": true` the same pattern also appears in the middle of every cell, so there is something to see anywhere. Use public places only.

## Try it

```sh
python3 plugin.py &
python3 ../../tools/testbroker.py . --punten --plek 52.0907,5.1214
python3 -m unittest discover -s test
```

The test broker prints the request, the places that pass, the ones that are dropped and why.
