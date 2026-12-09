# Build an app for openBolle

openBolle is a round dashboard screen with a Dutch voice assistant. This repo contains the app tools, starter projects and five examples you can read and run.

| What do you want to build? | Where it runs | Start here |
| --- | --- | --- |
| A voice tool, a dashboard screen or a connection to an online service | Your code runs on the server. openBolle uses the network to reach it. | [Python starter](sjabloon/mijnapp/) or [TypeScript starter](sjabloon/mijnapp-ts/) |
| A way for a phone app to send events to openBolle over Bluetooth | Only on the openBolle device itself. It reads a signed file with rules for the phone app. | [Accessory starter](sjabloon/mijnaccessoire/) |

If your idea needs an online API and Bluetooth messages from a phone, make two apps. One handles each connection. Give each app its own ID and installation steps. For instructions you can give a coding assistant, read the [agent guide](AGENTS.md).

## Try a server app

Install Node.js 22 or newer. The Python example also needs Python 3. Run these commands in a terminal.

```sh
npx github:TriplePlayLabs/openbolle-apps nieuw mijn-app
cd mijn-app
npx github:TriplePlayLabs/openbolle-apps controleer --contract --lokaal
npx github:TriplePlayLabs/openbolle-apps dev
```

Open the local address printed by the last command. Call the sample tool and try its screen button. The app runs on your computer with sample data. The [BolleOS simulator](https://openbolle.nl/simulator#bouwen) lets you check how the device renders a screen. For a USB preview on your own openBolle, enable debug mode and start the local server with `dev --bolle`.

## Try an accessory app

An accessory app works only on the openBolle device itself, never on a phone. It makes the device pose as the Bluetooth accessory of an app on your phone, and a phone cannot be the accessory of an app running on that same phone.

```sh
npx github:TriplePlayLabs/openbolle-apps nieuw mijn-accessoire --soort accessoire
cd mijn-accessoire
npx github:TriplePlayLabs/openbolle-apps sleutel
npx github:TriplePlayLabs/openbolle-apps onderteken
npx github:TriplePlayLabs/openbolle-apps controleer
npx github:TriplePlayLabs/openbolle-apps winkel
```

Create the signing key once and keep it private. Sign again after each change to the profile. Use the accessory tab in the simulator to test how the rules interpret an event. Real phone pairing needs a device.

## Examples

- [Reisgids](apps/reisgids/) looks up nearby sights with approximate location.
- [Homey](apps/homey/) connects an account and controls home devices.
- [Tesla](apps/tesla/) shows battery level, range and charging status. It also passes the battery level and range to openBolle, so openBolle can suggest a fast charger when the battery runs low.

The Audi app has been removed: it signed in through an unofficial myAudi login. Apps here only use official APIs and logins. Anyone may build their own plugin for their car.

## Apps for a car

An app for a car brand can tell openBolle what the car itself knows. Every brand uses the same shape, so openBolle treats each car alike. Request `voertuig:energie` to pass on the battery or tank level, the range and whether the car is charging. Request `voertuig:snelheid` to pass on the speed the car measures. openBolle then asks your app with `POST /voertuig`, and you answer with the fields you know: `accu_pct`, `tank_pct`, `bereik_km`, `laadt` and `energie_leeftijd_s`, or `snelheid_kmh` and `leeftijd_ms`. For the route planner with charging stops, `accu_pct`, `bereik_km`, `laadt` and `energie_leeftijd_s` are enough for any brand. Add the odometer (`km_stand`), the charging power, a vehicle id and the model if the brand reports them: the platform then learns the real consumption and charging speed of each car by itself. Answer from your last known status and give its real age. Never wake the car for this request. When the battery or tank runs low, openBolle shows the nearest fast charger or fuel station. The energy part needs BolleOS 1.0.21. The [vehicle data reference](https://openbolle.nl/docs/ontwikkelen/naslag/voertuig) (Dutch) lists the fields and limits, and [Tesla](apps/tesla/) is a working example.

Use the [development guide](https://openbolle.nl/docs/ontwikkelen/) for the full workflow. The [manifest schema](schema/app.schema.json) lists the accepted fields. Keep names such as `plugin.py`, `maakPlugin` and `/plugin/v1/` as written in the starter. The runtime uses those names.

## Share your work

Follow [Contributing](CONTRIBUTING.md) to submit a server app. Publish an accessory app in a store signed with your own key. The [store guide](https://openbolle.nl/docs/ontwikkelen/) explains how people can add it. The SDK and examples use the [MIT licence](LICENSE), unless an app specifies a different licence.
