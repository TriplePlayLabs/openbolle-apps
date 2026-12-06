# Build an app for openBolle

openBolle is a driving companion built on open data. The **openBolle app** on the phone is the heart of it; **Bolle**, a round dashboard screen that people build themselves, is the companion next to the app. This repo contains the app tools, starter projects and four examples you can read and run.

You build a server app once. It then works in the openBolle app on the phone and on Bolle, with the same answers. Apps are used by tapping and reading; there is no voice control.

| What do you want to build? | Where it runs | Where people use it | Start here |
| --- | --- | --- | --- |
| A screen with values, lists and buttons, or a connection to an online service | Your code runs on the openBolle server. | In the openBolle app and on Bolle | [Python starter](sjabloon/mijnapp/) or [TypeScript starter](sjabloon/mijnapp-ts/) |
| A way for another phone app to send events to Bolle over Bluetooth | Bolle reads a signed file with rules for that phone app. | On Bolle only | [Accessory starter](sjabloon/mijnaccessoire/) |

If your idea needs an online API and Bluetooth messages from a phone, make two apps. One handles each connection. Give each app its own ID and installation steps. For instructions you can give a coding assistant, read the [agent guide](AGENTS.md).

## Try a server app

Install Node.js 22 or newer. The Python example also needs Python 3. Run these commands in a terminal.

```sh
npx github:jolynstudios/openbolle-apps nieuw mijn-app
cd mijn-app
npx github:jolynstudios/openbolle-apps controleer --contract --lokaal
npx github:jolynstudios/openbolle-apps dev
```

Open the local address printed by the last command. Call the sample tool and try its screen button. The app runs on your computer with sample data. The [BolleOS simulator](https://openbolle.nl/simulator#bouwen) lets you check how the device renders a screen. For a USB preview on your own Bolle, enable debug mode and start the local server with `dev --bolle`.

## Try an accessory app

```sh
npx github:jolynstudios/openbolle-apps nieuw mijn-accessoire --soort accessoire
cd mijn-accessoire
npx github:jolynstudios/openbolle-apps sleutel
npx github:jolynstudios/openbolle-apps onderteken
npx github:jolynstudios/openbolle-apps controleer
npx github:jolynstudios/openbolle-apps winkel
```

Create the signing key once and keep it private. Sign again after each change to the profile. Use the accessory tab in the simulator to test how the rules interpret an event. Real phone pairing needs a device.

## Examples

- [Kilometers](apps/kilometers/) remembers trips for one installation.
- [Reisgids](apps/reisgids/) looks up nearby sights with approximate location.
- [Homey](apps/homey/) connects an account and controls home devices.
- [Tesla](apps/tesla/) shows battery level, range and charging status. It also passes the battery level and range on, so a fast charger can be suggested when the battery runs low.

Apps here only use official APIs and logins. Anyone may build their own app for their car.

## Apps for a car

An app for a car brand can tell Bolle what the car itself knows. Every brand uses the same shape, so Bolle treats each car alike. Request `voertuig:energie` to pass on the battery or tank level, the range and whether the car is charging. Request `voertuig:snelheid` to pass on the speed the car measures. Bolle then asks your app with `POST /voertuig`, and you answer with the fields you know: `accu_pct`, `tank_pct`, `bereik_km`, `laadt` and `energie_leeftijd_s`, or `snelheid_kmh` and `leeftijd_ms`. Answer from your last known status and give its real age. Never wake the car for this request. When the battery or tank runs low, Bolle shows the nearest fast charger or fuel station. The [vehicle data reference](https://openbolle.nl/docs/ontwikkelen/naslag/voertuig) (Dutch) lists the fields and limits, and [Tesla](apps/tesla/) is a working example.

Use the [development guide](https://openbolle.nl/docs/ontwikkelen/) for the full workflow. The [manifest schema](schema/app.schema.json) lists the accepted fields. Keep names such as `plugin.py`, `maakPlugin` and `/plugin/v1/` as written in the starter. The runtime uses those names.

## Share your work

Follow [Contributing](CONTRIBUTING.md) to submit a server app. Publish an accessory app in a store signed with your own key. The [store guide](https://openbolle.nl/docs/ontwikkelen/) explains how people can add it. The SDK and examples use the [MIT licence](LICENSE), unless an app specifies a different licence.

## What is open, and where to read more

- **Open data.** openBolle runs on open sources that allow commercial use. The app and Bolle talk to the openBolle server, apart from a few exceptions such as the map tiles in the app; the [sources page](https://openbolle.nl/docs/hoe-het-werkt/bronnen) lists every source.
- **An open device.** Bolle is never locked down: anyone can flash their own software. Over-the-air updates of BolleOS are signed.
- **Open apps.** The app protocol, the [manifest schema](schema/app.schema.json), the SDK and these examples are open. Anyone can run a store.

The documentation is on openbolle.nl, in Dutch: [the openBolle app](https://openbolle.nl/docs/app), [Bolle](https://openbolle.nl/docs/bolle), [how it works](https://openbolle.nl/docs/hoe-het-werkt), [build an app](https://openbolle.nl/docs/ontwikkelen), [Wat we verzamelen](https://openbolle.nl/docs/hoe-het-werkt/wat-we-verzamelen) (what is collected and what is not) and the [live traffic dashboard](https://openbolle.nl/dashboard). The main repo is [openbolle](https://github.com/jolynstudios/openbolle).
