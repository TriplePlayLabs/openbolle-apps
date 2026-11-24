# Audi

An app for Bolle that shows how far your Audi will still go, how full the tank or battery is, whether it is locked,
whether a door or window is open, whether it is charging, and where it is parked. Open it on Bolle, see the tank or
battery on your home screen, or ask: *"Hey Bolle, hoe ver kom ik nog met de Audi?"*

The user manual (Dutch), with the setup steps, is in [handleiding.md](handleiding.md); the openBolle site shows it as
the app's page.

## How it works

- **Unofficial.** Audi has no public API. The app talks to myAudi the way the myAudi app does. Audi can change
  that at any time, and then the app stops working until it is updated.
- **Sign-in:** you enter your myAudi e-mail address and password in the app's settings (the password is a secret
  setting, stored encrypted by openBolle). The app signs in at the VW Group's Auth0 login
  (`group.identity.vwgroup.io`, the myAudi app's public client, PKCE) and keeps only the tokens in its small storage.
  A wrong password is not tried again until you change the settings, so Audi does not lock your account.
- **Read-only.** Locking, unlocking and climate control are not supported: on this login Audi does not offer the
  old remote actions (they also need your S-PIN). See *Later* below.
- **Frugal:** Audi meters requests per day and can block accounts that ask too much. A question uses a status at most
  5 minutes old, the screen one at most 15 minutes old; the car list is fetched once; when Audi reports fewer than 20
  calls left for the day, only the stored status is shown. The car is never woken up: you see what it last sent to
  Audi.
- **Europe only** (the `emea` servers of CARIAD).
- **Privacy:** the parking position is only fetched when you ask for it and is not stored. Nothing about you goes to
  a log.

## Tools and screen

| | |
|---|---|
| `auto_status` | range, fuel or battery %, mileage, locked, doors and windows. Not locked or a window open: also an alert on screen |
| `laadstatus` | battery, plugged in, charging power, time to full, charge target (e-tron and plug-in hybrid) |
| `waar_staat_mijn_auto` | parking position as coordinates rounded to about 100 m (no street name: that would need another host) |
| block `audi` | the app's screen: the battery (EV) or tank as the value with a ring, then range, lock and doors/windows, charging, mileage and the time of the status (see below) |

Hosts: `group.identity.vwgroup.io` (sign-in, token refresh), `emea.bff.cariad.digital` (status, parking position),
`app-api.live-my.audi.com` (the list of cars, once).

## On Bolle

Since 1.2.0 the screen is a `waarde` screen (BolleOS 1.2), like the speed: the percentage large with a ring, the range
under it. The voice assistant reads the lines:

```json
{"soort": "waarde", "blok": "audi", "titel": "Audi", "waarde": "69%", "meter": 69, "regel": "300 km bereik",
 "regels": ["300 km bereik", "Op slot, alles dicht", "Laadt 11 kW, vol om 10:44", "Kilometerstand 43.740 km",
            "Stand van 09:09"]}
```

The home screen shows *Audi 69%*. An older Bolle (BolleOS 1.1) shows three lines under the value. The app has no
buttons: it only reads. A plug-in hybrid shows
the tank as the value and *Accu 92% (48 km elektrisch)* as the second line; with no percentage the range is the value
(*412 km*). Not set up yet: no value, and the lines say what to fill in.

**Alert by itself** (right `meldingen:sturen`, which the app already had for the alerts with `auto_status`): when
charging goes from `charging` to finished, the block carries
`{"id": "laden-klaar-<time>", "titel": "Audi klaar met laden", "icoon": "bolt", "kleur": "ok", "geluid": "SFX_MSG"}`
for two hours, and the platform passes it to Bolle once. *Not locked* or *a window open* only come with a question: the
app cannot tell whether the car is parked or being driven without fetching the parking position, which it only does
when you ask.

## For app builders

Written in TypeScript with the SDK in `sdk/typescript`. `src/stand.ts` turns CARIAD's `selectivestatus` answer into
a status and Dutch sentences, without network, so it can be tested with recorded shapes:

```
npm ci
npm test                         # parser, screen, alert and login-form tests (test/stand.test.mjs)
node test/nep-audi.mjs 4791      # a fake myAudi (login, tokens, car list, status) for end-to-end tests
AUDI_IDENTITY=http://127.0.0.1:4791 AUDI_BFF=http://127.0.0.1:4791 \
AUDI_GRAPHQL=http://127.0.0.1:4791/vgql/v1/graphql npx github:jolynstudios/openbolle-apps dev
```

The fake account is `test@example.com` / `goed-wachtwoord`.

## Later

- Lock/unlock and climate control (with `bevestigen: true` and `rijden: false`), once a working path exists on the
  Auth0 login.
- A sign-in for accounts with two-step verification.

## Credits

Protocol knowledge based on [audi_connect_ha](https://github.com/audiconnect/audi_connect_ha) (MIT, © 2019 Arjen
van Rhijn and contributors): the Auth0 client and parameters, the token refresh, the car list, the `selectivestatus`
jobs and their field names, and the parking position. This app is a port, not a copy; it fills in the Auth0 login
form itself, where audi_connect_ha has the user sign in in a browser. Audi, myAudi and e-tron are trademarks of
AUDI AG. This app is not made or endorsed by Audi; the logo is openBolle's own.
