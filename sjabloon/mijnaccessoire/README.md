# Your first accessory app

This starter describes how openBolle should react to a phone event. It runs only on the openBolle device itself, not on a phone: the device poses as the Bluetooth accessory of a phone app, and a phone cannot be the accessory of an app on that same phone. Edit the rules in `profiel.json`. Open the accessory tab in the [simulator](https://openbolle.nl/simulator#bouwen) and try an event you expect to match, then one you expect openBolle to ignore.

In this folder, create your signing key once with `npx github:TriplePlayLabs/openbolle-apps sleutel`. Keep the private key safe. After each profile change, run:

```sh
npx github:TriplePlayLabs/openbolle-apps onderteken
npx github:TriplePlayLabs/openbolle-apps controleer
npx github:TriplePlayLabs/openbolle-apps winkel
```

For a release, raise `versie` in both `app.yaml` and `profiel.json` before signing. Compare the store code on openBolle with the code from your key. Use `installeer` with a trusted store and a USB data cable to test on your own device. Test actual pairing with the phone app. See the [accessory guide](https://openbolle.nl/docs/ontwikkelen/).
