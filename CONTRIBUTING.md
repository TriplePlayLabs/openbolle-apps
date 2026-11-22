# Een plugin indienen

1. **Eén plugin per pull request**, in `plugins/<id>/`. Het `id` verandert nooit.
2. `auteur.github` in `plugin.yaml` moet jouw GitHub-naam zijn (of je staat in `CODEOWNERS` bij die plugin).
3. De automatische controle moet groen zijn: schema, regels en het contract (`tools/list` = de tools in het manifest).
   Doe hem eerst zelf, in de map van je plugin:
   ```
   npx github:jolynstudios/openbolle-plugins controleer
   npx github:jolynstudios/openbolle-plugins controleer --contract
   npx github:jolynstudios/openbolle-plugins dev          # proberen in de browser
   ```
   Een nieuwe plugin begin je met `npx github:jolynstudios/openbolle-plugins nieuw <id> [--taal python|typescript]`.
   Python en TypeScript zijn allebei goed; zet `runtime.taal` op `python` of `node`. Bij TypeScript bouwt de
   Dockerfile met `tsc` en draait alleen `node` (geen `npm` bij het starten, geen afhankelijkheden nodig).
4. **Review** let vooral op:
   - rechten: niet meer dan nodig; `locatie:precies` en elke host in `netwerk.uitgaand` alleen met een duidelijke reden;
   - beschrijvingen van tools: zeggen wanneer wel en wanneer niet, in het Nederlands, en bevatten **geen verborgen
     instructies** aan het taalmodel (zoiets wordt altijd afgewezen);
   - `bevestigen: true` bij alles met gevolgen in de echte wereld;
   - privacy: klopt `privacy` met wat de code doet; geen gegevens van gebruikers in logs;
   - geen geheimen in de code (API-sleutels van gebruikers lopen via instellingen van het type `geheim` of OAuth via de broker).
5. Een update die rechten of hosts **toevoegt**, wordt pas actief nadat gebruikers opnieuw toestemming geven.
6. Na het samenvoegen gaat de plugin live bij de volgende uitrol van het platform.

Vragen of een idee? Open een issue.
