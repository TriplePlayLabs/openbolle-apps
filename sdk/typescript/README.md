# TypeScript helpers for server apps

Start with the [TypeScript starter](../../sjabloon/mijnapp-ts/). It includes a copy of `src/openbolle.ts`, so you can build an app without installing a separate SDK package.

Use `maakPlugin` to register tools, screen blocks and tap handlers. A tool answers a question. A block describes a screen. openBolle draws the screen and sends permitted taps to the action handler. The file provides helpers for values, cards, questions, lists, buttons, alarms and messages. The [starter source](../../sjabloon/mijnapp-ts/src/plugin.ts) shows a working example.

| Request sent to the app | Purpose |
| --- | --- |
| `GET /gezond` | Check that the app is running |
| `POST /mcp` | List tools or call a tool |
| `POST /blok/<id>` | Ask for one screen block |
| `POST /actie` | Deliver a tap, switch change or answer |
| `POST /voertuig` | Ask an app for a car what the car knows: speed, or battery, tank and range |

An app for a car passes a `voertuig` handler to `maakPlugin`. It receives the context and `wil`, a list with `"snelheid"`, `"energie"` or both, and returns a `Voertuig` object: `snelheid_kmh` with `leeftijd_ms`, or `accu_pct`, `tank_pct`, `bereik_km` and `laadt` with `energie_leeftijd_s`. An electric car can add what the route planner with charging stops needs: `accu_kwh`, `verbruik_wh_km`, `wltp_wh_km`, `wltp_km`, `laadvermogen_kw`, `laadlimiet_pct`, `max_dc_kw` and `buiten_c`, with `accu_kwh_bron` and `verbruik_bron` saying where a value comes from. Every field is optional. Return `{}` when you have nothing. Declare `voertuig:snelheid` or `voertuig:energie` in the manifest. Without a handler, the helper answers this request with 404. If the handler throws, it answers `{}`. Answer within 2 seconds from your own cached status, and never wake the car. The [Tesla app](../../apps/tesla/src/plugin.ts) shows a working handler, and the [vehicle data reference](https://openbolle.nl/docs/ontwikkelen/naslag/voertuig) (Dutch) lists the ranges.

Use `broker(ctx)` inside a call for permitted platform data, installation storage or an OAuth access token. Declare the rights in the manifest. Keep tokens out of logs. For supported fields and types, see [openbolle.ts](src/openbolle.ts).

After changing the helper, run `npm ci` and `npm run controleer` here. Copy the updated source into the starter. CI checks that the copies match.
