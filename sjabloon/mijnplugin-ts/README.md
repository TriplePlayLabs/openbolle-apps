# Sjabloon: plugin in TypeScript

Hetzelfde als `sjabloon/mijnplugin` (Python), maar in TypeScript: één tool en één blok, allebei `hallo`.

```
plugin.yaml            het manifest (runtime.taal: node)
src/plugin.ts          jouw code: de tools en blokken
src/openbolle.ts       de server en de terugroep-API (kopie van sdk/typescript; niet aanpassen)
Dockerfile             bouwt met tsc, draait op node:22-alpine als gewone gebruiker, poort 8080
controleer-kopie.mjs   kijkt of src/openbolle.ts nog gelijk is aan de bron
```

## Beginnen

Het snelst: `npx github:jolynstudios/openbolle-plugins nieuw <jouw-id> --taal typescript`, dan in die map
`npx github:jolynstudios/openbolle-plugins dev` (installeert, bouwt en start alles, met Bolle in de browser). Met de hand:

1. Kopieer deze map naar `plugins/<jouw-id>/` en zet `id` in `plugin.yaml` gelijk aan de mapnaam.
2. Pas `plugin.yaml` en `src/plugin.ts` aan. De namen in `tools: { ... }` moeten precies gelijk zijn aan de tools in
   het manifest.
3. Bouwen en starten (Node 22 of nieuwer):
   ```
   npm install
   npm run dev                       # tsc en daarna node dist/plugin.js op poort 8080
   POORT=8081 npm start              # op een andere poort
   ```
4. Proberen, vanuit de hoofdmap van de repo:
   ```
   BROKER_URL=http://127.0.0.1:8000 npm start --prefix plugins/<jouw-id> &
   python3 tools/testbroker.py plugins/<jouw-id> hallo '{"naam": "Anna"}'
   python3 tools/controleer.py plugins/<jouw-id>
   python3 tools/controleer.py --contract plugins/<jouw-id>   # met Docker
   ```

## Tools en blokken

```ts
import { maakPlugin, broker } from "./openbolle.js";

maakPlugin({
  tools: {
    hallo: (ctx, args) => `Hallo ${typeof args.naam === "string" ? args.naam : "daar"}!`,
  },
  blokken: {
    // id uit plugin.yaml; nodig: recht blokken:tonen
    hallo: (ctx) => ({ titel: "Hallo", waarde: "hoi", regels: ["Eerste regel", "Tweede regel"] }),
  },
});
```

Gooit een tool een fout, dan krijgt het taalmodel een korte melding (`Dat lukt nu niet (TypeError).`), nooit de
stack. Data van het platform, opslag en OAuth gaan via `broker(ctx)`: zie `sdk/typescript/README.md`.

## Kopie van openbolle.ts

`src/openbolle.ts` is een kopie van `sdk/typescript/src/openbolle.ts`, zodat het sjabloon werkt zonder npm-pakket.
Verbeter je iets, doe dat dan in de bron en kopieer hem. `npm run kopie` zegt of ze nog gelijk zijn.
