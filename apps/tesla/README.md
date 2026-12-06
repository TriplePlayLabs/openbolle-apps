# Tesla

Open the app on Bolle or glance at the home screen for battery level and range. Bolle uses the last known status when the car is asleep. Tap **Ververs** to check now, or **Wekken** to wake it while parked. The app also shows charging and lock status. From version 1.3.0 it passes the battery level and range to Bolle. When the battery runs low, Bolle (BolleOS 1.0.21) shows the nearest fast charger by itself.

You need your own Tesla developer app and authorisation from the Tesla account that holds the car. Start with the [Dutch setup guide](handleiding.md). Check pricing and billing limits in your Tesla developer account before connecting. A request limit in the app cannot guarantee a particular bill.

## For developers

This TypeScript example turns vehicle data into a screen and sends an alert when charging finishes. It avoids waking the car during routine checks. The `voertuig` function in [src/plugin.ts](src/plugin.ts) answers `POST /voertuig` with `accu_pct`, `bereik_km`, `laadt` and `energie_leeftijd_s` (permission `voertuig:energie`), plus what the route planner with charging stops needs: `accu_kwh` and `max_dc_kw` from a small table per model (the Fleet API does not report usable kWh), `wltp_km` (rated range at 100%), `laadvermogen_kw`, `laadlimiet_pct`, `buiten_c`, and `verbruik_wh_km` learned from your own trips (battery drop against kilometres without charging in between, see [src/energie.ts](src/energie.ts)). It reads the same cached status as the screen, so the car stays asleep. Read [app.yaml](app.yaml) for the permissions. Run `npm ci` and `npm test` in this folder to check the screen and alerts with sample data.
