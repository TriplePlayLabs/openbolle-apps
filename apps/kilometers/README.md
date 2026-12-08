# Kilometers

A mileage log for the Dutch tax rules, business (zakelijk) and private (privé), kept automatically or by tapping.

## For the user

- **Automatic trips.** When the car starts driving, a trip begins. When it stands still for five minutes, the trip ends. A new trip is business or private according to the setting *Een nieuwe rit is*. Turn this off with *Ritten vanzelf bijhouden*; then only trips you start yourself count.
- **One tap.** *Zakelijk* or *Privé* starts a trip yourself, *Klaar* ends it. In the list of recent trips the switch means business: on is zakelijk, off is privé.
- **Check a trip when parked.** *Ritten* opens the latest trip: adjust the distance (+1, -1, +10, -10 km), pick a purpose with *Doel* (Woon-werk and your fixed purposes from the settings), go to the previous trip, or delete it after confirming. Taps never work while driving. While driving openBolle shows one line: the running trip and its distance.
- **What counts.** For a company car (*Auto van de zaak*) the app shows private kilometres this year against the 500 km limit. For your own car it shows business kilometres this month with the tax-free allowance or deduction (EUR 0.25 per km in 2026, EUR 0.23 in 2024 and 2025). Commuting counts as business for a company car.
- **Home and work.** *Thuis/werk* stores the current rounded location as home or work. Trips starting or ending there show the home or work address from the settings, and a trip between them gets the purpose Woon-werk.
- **Odometer.** Enter *Kilometerstand nu* in the settings. The app then fills in the start and end reading of each trip. Enter it again now and then; a difference shows up in the export as *niet geregistreerd* (unregistered kilometres count as private for the tax office).
- **Export.** In the openBolle app, tap *Rittenlijst (CSV)* for this year or last year and share the file. It has the columns of the Belastingdienst model: date, times, start and end reading, departure and arrival address, business or private, purpose or route, plus the car (make, type, licence plate) and totals.

The distance is an estimate. It adds up straight lines between locations rounded to about 1 km, taken whenever openBolle or the phone refreshes the app (about every two minutes) while the car drives. Without a connection in the car nothing is measured; adjust the distance afterwards. This is a tool to help you keep a log, not a certified trip registration system.

## For developers

Python server app without internet access. Code lives in small modules in `km/` (see the header of `plugin.py`); `plugin.py` is only the HTTP side. Data is stored per installation in the broker's storage (`opslag:klein`): key `staat` and one key per year (`ritten-YYYY`, this year and last year). Version 1 data (key `ritten`) is converted once without losing totals. The app never logs trips or locations.

Endpoints: `POST /blok/kilometers` (the screen, and automatic tracking from `rijdt` and the rounded location in the context), `POST /actie` (taps), `POST /export` (`{"jaar"}` returns `{"bestand", "csv"}`; the platform serves it as `GET /v1/apps/kilometers/export?jaar=` to the phone), `POST /mcp` (voice tools) and `GET /gezond`.

Run `python3 -m unittest discover -s test` from this folder.
