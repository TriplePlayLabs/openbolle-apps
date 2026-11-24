# Kilometers (mileage log)

Keep track of business and private trips with your voice. Handy for a lease or company car, where Dutch drivers keep a
*kilometerregistratie*. One of openBolle's own plugins, and the example of a plugin that uses **storage**
(`opslag:klein`) and needs no internet at all.

Ask, for example: *"Noteer een zakelijke rit naar Utrecht, kilometerstand 45230"*, *"De rit is klaar, eindstand
45318"*, *"Noteer 24 kilometer privé naar de sportschool"*, *"Hoeveel zakelijke kilometers deze maand?"*

| Tool | What it does |
|---|---|
| `rit_start` | starts a trip: business (`zakelijk`) or private (`privé`), odometer at departure, destination or purpose |
| `rit_einde` | ends the running trip with the odometer at arrival and gives the distance |
| `rit_noteer` | logs a whole trip at once: distance in km, or start and end odometer, with purpose |
| `kilometers_overzicht` | business and private km and number of trips: this month, last month or this year; the last trip; a running trip |
| `laatste_rit_wissen` | deletes the running trip, or else the last logged trip (and takes it out of the totals); asks first (`bevestigen: true`) |

Checks: odometer readings between 0 and 2,000,000 km, the end reading not below the start, at most 2,000 km per trip.
If a start reading is lower than the previous end reading the trip is logged with a warning (you may be logging an
older trip). Commuting counts as business use for a company car, so the voice assistant is told to log it as
`zakelijk`. Times and months use Dutch time (Europe/Amsterdam); a trip counts in the month it started.

Tile **Kilometers** (can go on the home screen): business km this month as the value, then private km, number of
trips, a running trip (*Rit loopt sinds 08:12, begin 45230*) and the totals for this year.

## Storage

Everything is stored with the broker under one key, `ritten`, per installation (`/plugin/v1/opslag/ritten`):

```json
{"v": 1,
 "loopt": {"t": 1795420320, "s": "z", "b": 45230, "d": "Utrecht"},
 "ritten": [["2026-11-24", "z", 45230, 45318, 88, "Utrecht"]],
 "maanden": {"2026-11": [412, 88, 9, 3]}}
```

- `ritten`: the **last 100 trips** (date, z/p, start, end, km, purpose of at most 40 characters).
- `maanden`: totals for the **last 25 months** (business km, private km, business trips, private trips). They are
  kept separately, so the month and year totals stay right after old trips drop out of the list.
- The whole value stays under 14 KB (`runtime.opslag_kb: 16`); if it would grow larger, the oldest trips go first.

This is an aid, not a complete trip administration for the Dutch tax authority: that needs every trip with addresses
and the route, kept for years. Use the totals to check your own records, or to keep an eye on the 500 km a year of
private use allowed with a *verklaring geen privégebruik*.

## Privacy

Only what you say is stored, with the openBolle broker, until you delete the trip, it drops out of the last 100, or you
remove the plugin. No location, no internet, nothing in logs.
