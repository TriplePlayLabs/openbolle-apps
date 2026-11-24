# APK & auto (MOT and car)

When does your car need its APK (the Dutch MOT) again? Bolle tells you, and warns you when it is due within a month,
already expired, or when a manufacturer recall is open for your car. You can also ask for make, model, colour, year
and fuel, or about any other Dutch number plate. One of openBolle's own plugins, using a free service on the internet
without an account or a key.

Ask, for example: *"Wanneer moet mijn auto door de APK?"*, *"Staat er een terugroepactie open?"*,
*"Wat voor auto heeft kenteken GV-123-B?"*

| Tool | What it returns |
|---|---|
| `apk_status` | APK expiry date and days left (or how long ago it expired), and whether a recall is open |
| `auto_info` | make, model, colour, first registration (year), fuel, Euro emission class and the APK date |
| `terugroepacties` | open recalls: how many, what the defect is and how serious (the RDW risk rating) |

Each tool takes an optional `kenteken`: a different number plate the user names. That plate is looked up and not
stored. Without it the plugin uses the plate from the settings.

Tile **APK** (can go on the home screen): days left (*nog 43 d*, *verlopen*), a meter showing how much of a year is
left, the expiry date, make and model, and the number of open recalls. Without a plate in the settings it says
*Stel je kenteken in*.

**Alert:** with the right `meldingen:sturen`, `apk_status` and `terugroepacties` return a `melding` when it matters:
APK within 30 days (`cal`, colour `agenda`, sound `SFX_AGENDA`), APK expired (`warn`, `gevaar`, `SFX_MSG`) or an
open recall (`warn`, `ernstig`, `SFX_MSG`). Otherwise the answer is spoken without an alert.

## Setting

| Setting | Type | What |
|---|---|---|
| `kenteken` | text | Your number plate, e.g. `GV-123-B`. Dashes and spaces are allowed; the plugin strips them and uses capitals. |

## Data

[RDW Open Data](https://opendata.rdw.nl) (Socrata API, no key), only the host `opendata.rdw.nl:443`:

| Dataset | ID | Used for |
|---|---|---|
| Gekentekende voertuigen | `m9d7-ebf2` | make, model, colour, APK expiry (`vervaldatum_apk`), first registration, open recall indicator |
| Gekentekende voertuigen brandstof | `8ys7-d773` | fuel(s) and Euro class (`uitlaatemissieniveau`) |
| Terugroep_actie_status | `t49b-isb7` | recalls per plate; `code_status` `O` = open, `P` = repair reported by the manufacturer |
| Terugroep_actie | `j9yg-7rg9` | per recall (`referentiecode_rdw`): defect description and RDW risk rating |

The RDW updates these datasets once a day, so answers stay in memory for an hour (recall descriptions for a day).

## Privacy

The plate in the settings is stored by the openBolle broker until you remove the plugin. The plugin itself stores
nothing and logs nothing. The plate goes to the RDW (a Dutch government agency) to look up the data; no location is
used.
