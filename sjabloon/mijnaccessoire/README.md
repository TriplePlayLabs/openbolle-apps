# Mijn accessoire

An accessory plugin for [Bolle](https://bolle.redlinewars.online). It is not a program but a profile: one JSON file
(`profiel.json`) that tells Bolle how to read the push notifications of an app on your phone, or how to act as the
Bluetooth accessory an app expects. Bolle only accepts it with your signature.

```bash
npx github:jolynstudios/openbolle-plugins sleutel       # once: your key, and the code of your store
npx github:jolynstudios/openbolle-plugins controleer    # is the profile valid?
npx github:jolynstudios/openbolle-plugins onderteken    # after every change to profiel.json
npx github:jolynstudios/openbolle-plugins winkel        # update winkel.json
npx github:jolynstudios/openbolle-plugins installeer    # optional: straight to your own Bolle over USB
```

Raise `versie` in `profiel.json` and `plugin.yaml` with every release: Bolle never goes back to a lower version.

Test in the [simulator](https://bolle.redlinewars.online/simulator) (tab *Accessoireplugin*) first. The format is
documented at [Accessoireplugins](https://bolle.redlinewars.online/docs/plugins/accessoire) (Dutch).

People add your store on Bolle with the address of `winkel.json`, for example
`https://raw.githubusercontent.com/<you>/<repo>/main/winkel.json`, and compare the code of your store.
