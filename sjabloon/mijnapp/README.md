# Your first Python server app

This starter gives openBolle one tool and one screen, both called `hallo`. Open a terminal in this folder. Install Node.js 22 or newer and Python 3, then run:

```sh
npx github:TriplePlayLabs/openbolle-apps controleer
npx github:TriplePlayLabs/openbolle-apps dev
```

Open the address the command prints. Call `hallo` and try **Zeg hallo** on the sample screen. Change the response in `plugin.py`. If you rename a tool or a block, update `app.yaml` as well.

The screen shows a value, a ring and a button. To try an alert, enable `proefmelding` in the preview settings. Remove unused permissions when you adapt the starter. Building an app for a car? Fill in the `voertuig(ctx, wil)` function in `plugin.py` and declare `voertuig:energie` or `voertuig:snelheid` in `app.yaml`. It returns `{}` until you do. The [vehicle data reference](https://openbolle.nl/docs/ontwikkelen/naslag/voertuig) (Dutch) lists the fields. See the [development guide](https://openbolle.nl/docs/ontwikkelen/) for checks and device testing.
