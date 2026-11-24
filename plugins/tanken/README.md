# Tanken (fuel)

The nearest fuel stations, with distance and whether they are open now, and the average Dutch pump price of Euro95,
diesel and LPG. One of openBolle's own plugins. Electric charging is in [laadpalen](../laadpalen).

Ask, for example: *"Waar kan ik tanken?"*, *"Is er een lpg-station in de buurt?"*, *"Wat kost benzine nu?"*

| Tool | What it returns |
|---|---|
| `tankstations` | the three nearest stations (straight-line distance), with brand, street and open/closed; optionally only stations with a given fuel (`euro95`, `superplus`, `diesel`, `lpg`, `cng`, `e85`, `waterstof`, `adblue`), radius 5 km (at most 15) |
| `brandstofprijs` | the national average pump price per fuel type from CBS, with the date and the change since a week earlier |

Tile **Tanken**: the average price of your fuel (setting *Brandstof van je auto*), for example `€2,15 Euro95`, and the
three nearest stations. With LPG as your fuel the tile only lists stations that sell LPG.

## No price per station

There is no free, open source of prices per fuel station in the Netherlands, so the plugin does not give them and does
not guess. It gives the national average from CBS and says that.

## Sources

- **Stations:** OpenStreetMap (`amenity=fuel`), through the [Overpass API](https://overpass-api.de). The query is a
  rectangle around your location, snapped to a 0.05° grid so nearby users share the cached answer (six hours in
  memory). Overpass's public server is often full (HTTP 502) and asks automated users to go easy, so the plugin waits
  at most 4 seconds and then falls back to [Nominatim](https://nominatim.openstreetmap.org) (also OpenStreetMap, at most
  40 stations per query, a smaller rectangle). After an Overpass failure the plugin skips Overpass for ten minutes, so
  not every question waits 4 seconds. If both fail, Bolle says the map cannot be reached right now.
- **Opening hours:** simple `opening_hours` values (`24/7`, `Mo-Fr 06:00-22:00; Sa 07:00-22:00`, overnight times) are
  read and turned into "open tot 22:00" or "dicht, open om 06:00", in Dutch time. Anything more complex is left out of
  the answer. Public holidays (`PH`) are ignored.
- **Fuel types:** only stations whose `fuel:*` tags say `yes`. Many stations have no fuel tags, so a filter can miss
  stations; Bolle says so.
- **Prices:** CBS open data, table [80416NED](https://opendata.cbs.nl/statline/#/CBS/nl/dataset/80416NED/table)
  (*Pompprijzen motorbrandstoffen; brandstofsoort, per dag*), fields `BenzineEuro95_1`, `Diesel_2`, `Lpg_3`. CBS updates
  it about once a week, so the latest day is usually a few days old. Cached for three hours.

Data © OpenStreetMap contributors ([ODbL](https://www.openstreetmap.org/copyright)); prices: CBS
([CC BY 4.0](https://www.cbs.nl/nl-nl/over-ons/website/copyright)).

## Privacy

Location rounded by the broker to about 1 km, only during a question or when the tile refreshes. Only a rectangle of a
few kilometres around it goes to Overpass (FOSSGIS, Germany) or Nominatim (OpenStreetMap Foundation); CBS gets no data
about you. Nothing is stored or logged by the plugin. Hosts: `overpass-api.de`, `nominatim.openstreetmap.org`,
`opendata.cbs.nl`.
