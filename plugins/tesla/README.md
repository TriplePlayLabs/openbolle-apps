# Tesla

An app for Bolle that shows how full your Tesla is, how far it will go, whether it is charging and whether it is
locked. Open it on Bolle, see the battery on your home screen, or ask: *"Hey Bolle, hoe vol is mijn Tesla?"*
(Technically it is a plugin: `app.yaml`, the `/blok` and `/mcp` endpoints.)

The user manual (Dutch), with the steps to connect your car, is in [handleiding.md](handleiding.md); the openBolle site
shows it as the app's page.

## How it works

- You use **your own app at Tesla**. Tesla asks that of everyone who wants to read a car's data. You create it once,
  for free. openBolle makes the connection possible but pays nothing and never sees your password.
- **Cost:** Tesla charges per request and gives you $10 of free credit each month. The app makes at most 3000
  requests a month (about $6), so it stays within that credit.
- **Frugal:** the screen checks at most once every 20 minutes. A sleeping Tesla is never woken by itself; Bolle asks
  first.
- **Privacy:** the app reads no location. Your Client ID, your Secret and the access to your car are stored encrypted
  with your Bolle, and deleted when you remove the app.

## On Bolle

The app's screen shows the battery large with a ring around the edge, and below it the range, charging and the lock:

```json
{"titel": "Tesla", "waarde": "52%", "meter": 52,
 "regels": ["266 km bereik", "Laadt 11 kW, vol om 17:30", "Op slot", "Binnen 20 °C, buiten 8 °C",
            "Kilometerstand 43.740 km", "Stand van 15:55"]}
```

The home screen shows *Tesla 52%*. Bolle shows three lines; the voice assistant reads all six. When the car is asleep
the third line says so (*Slaapt, stand van 09:09*). Not connected yet: no value, and the lines say
*Koppel eerst: Menu > Apps*.

**Alerts by themselves** (right `meldingen:sturen`): the block carries a `melding` while one of these is going on, and
the platform passes it to Bolle once:

| Alert | When | `id` |
|---|---|---|
| *Tesla niet op slot* | unlocked while nobody is in or at the car (`is_user_present` is false), status at most 6 hours old | `niet-op-slot` |
| *Tesla klaar met laden* | charging went from `Charging` to `Complete`; stays for 2 hours | `laden-klaar-<time>` |

Because the screen checks Tesla at most every 20 minutes, an alert can come up to about 20 minutes late. The Fleet API's
`vehicle_data` does not say whether the alarm or Sentry Mode was triggered, so there is no alert for that.

## For app builders

Written in TypeScript with the SDK in `sdk/typescript`. It is the example of an app where each user brings their own
OAuth client (settings of type `geheim`), of a screen with a meter, and of an alert in a block. `src/tegel.ts` turns a
status into the screen, the alerts and Dutch sentences without network, so it can be tested:

```
npm ci
npm test                         # test/tegel.test.mjs
```
