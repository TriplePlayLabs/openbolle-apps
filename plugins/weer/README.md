# Weer onderweg (weather on the road)

Weather that matters while driving: slippery roads, strong gusts, dense fog, thunderstorms and heavy rain in the next
three hours, with an alert and a sound on Bolle. And the weather at your destination, now or at an hour today or
tomorrow. One of openBolle's own plugins.

Bolle itself already shows the temperature and "rain in X minutes". This plugin does not repeat that: its value is the
**warnings for the road** and the **weather somewhere else**, such as where you are going.

Ask, for example: *"Wordt het glad onderweg?"*, *"Hoe is het weer in Groningen?"*,
*"Wat voor weer is het morgen om 8 uur in Utrecht?"*

| Tool | What it returns |
|---|---|
| `weer_hier` | now and the next hours at your location: temperature, feels-like, precipitation, wind and gusts, visibility; warnings first |
| `weer_daar` | the same for a place you name (Dutch places first), or at an hour today or tomorrow, or tomorrow's daytime summary |
| `waarschuwingen` | only the warnings for the road in the next three hours, or that there are none |

Tile **Weer** (can be chosen for the home screen): for example `-1° helder`, with warnings first, then the next hours.

## Warnings

Computed per hour from the forecast (current conditions plus the next three hours). These are not official KNMI
warnings, and Bolle says so.

| Warning | When | Alert colour, sound |
|---|---|---|
| IJzel (freezing rain) | weather code 56, 57, 66 or 67 | `ernstig`, `SPEECH_ICE_ON_ROAD` |
| Kans op gladheid | temperature ≤ 1 °C with precipitation, or with the dew point within 1 °C | `gevaar`, `SPEECH_SLIPPERY_ROAD` |
| Sneeuw | snow codes (heavy snow is `ernstig`) | `gevaar`, `SPEECH_SNOW_ON_ROAD` |
| Zware windstoten | gusts ≥ 60 km/h (≥ 75 km/h: `ernstig`) | `gevaar`, `SPEECH_STRONG_WIND` |
| Dichte mist | visibility < 200 m | `gevaar`, `SPEECH_POOR_VISIBILITY` |
| Onweer | codes 95–99 (with hail: `ernstig`) | `gevaar`, `SFX_MSG` |
| Hevige regen | ≥ 5 mm in an hour, or codes 65 and 82 | `gevaar`, `SFX_MSG` |

`weer_hier` and `waarschuwingen` return a `melding` (right `meldingen:sturen`) for the most serious warning; Bolle shows
it once the answer has been spoken. `weer_daar` mentions warnings at the destination in its answer, without an alert.

## Privacy and data

- Location: rounded by the broker to two decimals (about 1 km), only during a question or when the tile refreshes.
  It goes to Open-Meteo (OpenMeteo GmbH, Switzerland) through the platform's proxy; nothing is stored or logged by the
  plugin, answers stay in memory for ten minutes. Open-Meteo keeps its web server logs (which may contain coordinates)
  for up to 90 days.
- `weer_daar` sends the place name you say to Open-Meteo's geocoding (GeoNames), not your location.
- Hosts: `api.open-meteo.com`, `geocoding-api.open-meteo.com`.

## Source

Weather data by [Open-Meteo.com](https://open-meteo.com/), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Bolle names the source, and the tile says "Bron: Open-Meteo". Open-Meteo's free API is for non-commercial use, up to
10,000 calls a day; heavier or commercial use needs one of their paid plans.
