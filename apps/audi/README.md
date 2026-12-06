# Audi

Accu, bereik en laden van je elektrische Audi, op Bolle en in de openBolle-app. Via **Smartcar**, een gelicentieerde aggregator die de gegevens bij de Volkswagen Group haalt (VW Group Info Services). openBolle ziet geen wachtwoord en doet de inlog van de Audi-app niet na.

**Staat uit.** De app verschijnt pas in de winkel als openBolle een contract met Smartcar heeft en `SMARTCAR_CLIENT_ID` en `SMARTCAR_CLIENT_SECRET` in de geheimen van het platform staan (`geheimen/smartcar.env`). Vraag Smartcar eerst schriftelijk of nieuwe Audi-koppelingen in Nederland via VW Group Info Services gaan en niet via de inlog van de Audi-app.

## Voor ontwikkelaars

- [src/smartcar.ts](src/smartcar.ts) is het enige merkdeel: welke aanvragen, en het omzetten naar de vaste vorm.
- [src/auto.ts](src/auto.ts) is de gedeelde kern voor elke auto-app: zuinig kijken, het scherm, de assistent en `POST /voertuig`. Het is een kopie van `sdk/typescript/src/auto.ts`; `npm run kopie` kijkt dat na.
- OAuth doet de broker (zie `oauth` in [app.yaml](app.yaml)).
- De Smartcar-velden zijn nog niet tegen een echte Audi getest.

`npm ci && npm test` test het omzetten zonder netwerk.
