# Kia

Accu en laden van je elektrische Kia, op Bolle en in de openBolle-app. Via de **Pleos Vehicle Data API**, de officiële weg van Hyundai Motor Group in Europa (ook voor de EU Data Act). De eigenaar logt in op de pagina van Kia en kiest daarna zelf welke auto hij deelt. openBolle ziet geen wachtwoord.

**Staat uit.** De app verschijnt pas in de winkel als openBolle bij Pleos is goedgekeurd en `PLEOS_CLIENT_ID` en `PLEOS_CLIENT_SECRET` in de geheimen van het platform staan (`geheimen/pleos.env`). Aanvragen gaat in Pleos Playground: maak een project en vraag toegang tot de Vehicle Data API. Pleos vraagt drie links:

- Login redirect: `https://openbolle.nl/v1/oauth/pleos/terug`
- Data sharing agreement redirect: `https://openbolle.nl/v1/oauth/pleos/gedeeld`
- Data sharing end callback: `https://openbolle.nl/v1/oauth/pleos/gestopt`

De melding op `gestopt` is niet ondertekend. De broker gelooft hem daarom niet, maar vraagt met het eigen token bij Pleos na wat er nog gedeeld wordt. Pas dan wist hij de tokens en de opgeslagen stand, en stopt de app met ophalen.

Hyundai en Genesis werken net zo: kopieer deze map en zet `MERK` in [src/pleos.ts](src/pleos.ts), en `brand` en `Brand` in [app.yaml](app.yaml), op `hyundai` of `genesis`.

## Voor ontwikkelaars

- [src/pleos.ts](src/pleos.ts) is het enige merkdeel. Bevestigd uit de docs: de gedeelde auto's en de accu (`stateOfCharge`, `charging`). Nog te bevestigen: de veldnamen van tijd-tot-vol, kilometerstand en verversen. Bereik, laadlimiet en laadvermogen noemt Pleos niet.
- Pleos wijkt af van standaard-OAuth: andere namen, JSON, tokens onder `data`, geen PKCE. De broker vertaalt dat met `oauth.vorm` in app.yaml. Daar staan ook het keuzescherm na de toestemming en het stoppen van het delen bij ontkoppelen.
- [src/auto.ts](src/auto.ts) is de gedeelde kern, net als bij Audi.
- Nog niet tegen een echte Kia getest.

`npm ci && npm test` test het omzetten zonder netwerk.
