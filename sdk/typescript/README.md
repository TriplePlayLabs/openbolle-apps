# openBolle-plugin in TypeScript

Een klein hulpje voor plugins in TypeScript: één bestand, `src/openbolle.ts`, zonder afhankelijkheden (alleen
`node:http` en `fetch` uit Node 22). Het doet hetzelfde als het Python-sjabloon:

- `POST /mcp`: `tools/list` en `tools/call` (JSON-RPC). Gooit een tool een fout, dan krijgt het taalmodel
  `Dat lukt nu niet (TypeError).` met `isError: true`; nooit de melding of de stack.
- `POST /blok/<id>`: de inhoud van een tegel of lijst. Lukt het niet, dan staat er `Nu niet op te halen (...)`.
- `GET /gezond`: `{"ok": true}`.
- Verzoeken groter dan 64 KB worden geweigerd (413). Er wordt niets gelogd.

Er is (nog) geen npm-pakket. Het sjabloon `sjabloon/mijnplugin-ts` heeft een kopie van `src/openbolle.ts`; begin daar.

## Gebruik

```ts
import { maakPlugin, broker } from "./openbolle.js";

maakPlugin({
  tools: {
    // moet precies gelijk zijn aan de tools in plugin.yaml
    hallo: (ctx, args) => `Hallo ${typeof args.naam === "string" ? args.naam : "daar"}!`,

    files: async (ctx) => {
      const j = await broker(ctx).data<{ files: { weg: string }[] }>("verkeer", { soort: "file", n: 8 });
      return j.files.map((f) => f.weg).join("; ") || "Geen files.";
    },
  },
  blokken: {
    files: async (ctx) => ({ titel: "Files", waarde: "2 files", regels: ["A2: 4 km", "A12: 2 km"] }),
  },
});
```

Een tool geeft een tekst terug, of `{ tekst, fout: true }` als het niet lukte maar je zelf wilt zeggen wat er mis is
(bijvoorbeeld: nog niet gekoppeld).

## Terugroep-API

`broker(ctx)` gebruikt het `aanroep_token` uit de context en het adres uit `BROKER_URL` (standaard
`http://plugins:8000`, zoals in de container op het platform; met `tools/testbroker.py` is dat
`BROKER_URL=http://127.0.0.1:8000`).

| Functie | Pad | Recht |
|---|---|---|
| `data(soort, params)` | `GET /plugin/v1/data/<soort>?...` | `data:verkeer`, `data:laadpalen` |
| `opslag.lees(sleutel)` | `GET /plugin/v1/opslag/<sleutel>` (geeft `null` als er niets staat) | `opslag:klein` |
| `opslag.zet(sleutel, waarde)` | `PUT /plugin/v1/opslag/<sleutel>` | `opslag:klein` |
| `opslag.wis(sleutel)` | `DELETE /plugin/v1/opslag/<sleutel>` | `opslag:klein` |
| `oauthToken()` | `GET /plugin/v1/oauth/token` (geeft `null` als er nog niet gekoppeld is) | `oauth` in je manifest |

Geeft de broker iets anders dan 2xx, dan krijg je een `BrokerFout` met `status` (403: recht ontbreekt, 413: opslag vol).

## Controleren

```bash
npm install
npm run controleer      # tsc --noEmit
```

Pas je `src/openbolle.ts` aan, kopieer hem dan ook naar `sjabloon/mijnplugin-ts/src/`. De controle op GitHub kijkt of
beide gelijk zijn.
