# Submit a server app

1. Put one server app in `apps/<id>/` per pull request. Keep its ID when you update it. Set `auteur.github` to your GitHub name or check that you are listed as an owner for the app.
2. Describe the tools, example questions and on-device text in Dutch. Say when each tool helps. Write the README in English. Link a Dutch user guide from `presentatie.documentatie` if you have one.
3. Request only the access the app needs. Explain each outside host and any need for precise location. Use `bevestigen: true` for actions with real-world consequences. Write down which data the app uses. Keep personal data out of logs and credentials out of source control. An app for a car passes vehicle data in the shared `POST /voertuig` shape. Request `voertuig:energie` or `voertuig:snelheid` only for data the app can deliver, and never wake the car to answer. See the [vehicle data reference](https://openbolle.nl/docs/ontwikkelen/naslag/voertuig).
4. Add two 466 × 466 PNG screenshots and a caption for each to `presentatie.afbeeldingen`. You can take them in the [simulator](https://openbolle.nl/simulator#bouwen).
5. Run the checks below from the app folder. Try the app with `dev`. Check that a person can understand a failed connection as well as a successful one.
6. From the repo root, update the store index with `python3 tools/maak_winkel.py` using the workflow's Python dependencies. Include the updated index when it changes. Open the pull request and await review. New permissions or hosts need fresh approval from existing users.

```sh
npx github:jolynstudios/openbolle-apps controleer
npx github:jolynstudios/openbolle-apps controleer --contract
```

The contract check compares the running app with its manifest. The [CI workflow](.github/workflows/controleer.yml) shows the full set of checks used for this repo.

## Places on the map

An app with the right `kaart:punten` puts places on the map. With `kaart:waarschuwen` Bolle can also warn for them on the road. See [the example](apps/voorbeeld-punten/) for the request and the answer. These rules apply on top of the ones above.

1. **Say where the data comes from.** Name the source in the README and in `privacy.gegevens`: your own measurements, an open dataset with its licence, or reports from your users. Use data you are allowed to share. Do not copy places from another service's app or feed without its permission.
2. **You never get a user's location.** The broker asks per grid cell of about 5 km and shares one answer with every user. Do not try to work around this, for example with a tool or a setting that collects the place.
3. **Every place expires.** `geldig_s` is required and at most 24 hours. Give a moving or temporary thing a short life. Remove a place as soon as you know it is gone.
4. **Pick the kind honestly.** The kinds are `controle`, `gevaar`, `afsluiting`, `parkeren` and `plek`. Only the first three can warn. openBolle chooses the colour, icon, sound and timing. An app cannot mark a place as severe.
5. **Quality is measured.** Users answer "Staat het er nog?" after passing a place they were warned for. openBolle counts the answers per app, never per user. An app receives an answer only when it sets `punten.antwoorden: true` and that user agreed to share it.
6. **Consequences follow the score.** First the app's warnings go silent. If the score stays low, the app loses its warnings and only shows places. After that it leaves the store. A maintainer contacts the maker before the second and third step. An app can come back with an update that fixes the cause.
7. **No paid priority.** Places are not ranked by payment. A place is not an advertisement: do not use `plek` or `parkeren` to promote a business that paid to be shown, and do not offer makers or businesses a better position, a louder warning or a longer life for money.

## Share an accessory app

An accessory app belongs in your own signed store. Keep the signing key private and publish the signed profile, signature and store index. Follow the [store guide](https://openbolle.nl/docs/ontwikkelen/). To request a listing, open a pull request proposing your public store repository for the site's known-store list (`site/winkels.json`, `github.bekend`). If you cannot access the site source, open an issue here with your repository and store index URLs so a maintainer can propose the entry. Alternatively, give your repository the GitHub topic `openbolle-plugin`. Maintainers can run `node site/tools/haal_winkels.mjs --registraties` in the site repository to find registered stores. Registration helps maintainers find your repository. Share your store link directly with users. The website catalogue features built-in apps and the openBolle store. Each independent maker maintains their own store. Each person decides whether to trust the maker’s signing key.
