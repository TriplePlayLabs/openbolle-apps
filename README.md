# openBolle-plugins

Plugins voor [Bolle](https://openbolle.nl), de ronde car buddy op je dashboard. Een plugin geeft Bolle nieuwe
spraakfuncties ("Hey Bolle, waar kan ik snelladen?"), en later ook tegels en menu's op het scherm.

Iedereen kan een plugin maken. Een plugin komt op het platform via een pull request op deze repo; na de
automatische controle en een review gaat hij live bij de volgende uitrol.

## Hoe praat een plugin met de spraakassistent?

Niet met vaste commando's. Je beschrijft in `tools` wat elke tool doet en wanneer hij gebruikt moet worden, in gewone
taal. De spraakassistent krijgt die tools van de broker (alleen van plugins die op dat apparaat staan) en het taalmodel
kiest zelf welke past bij wat iemand vraagt. Schrijf de beschrijving dus voor het model: wat geeft de tool terug, en bij
welke vragen hoort hij. Zet daarnaast in `voorbeelden` een paar zinnen die mensen kunnen zeggen; die staan in de winkel,
op het toestemmingsscherm op Bolle en bij de plugin.

Wil je data van het platform gebruiken (laadpalen, verkeer), vraag dan het recht (`data:laadpalen`, `data:verkeer`) en
haal het op via de terugroep-API van de broker. Zo werkt de plugin *Verkeer* van openBolle zelf ook.

## Zo werkt een plugin

```
Bolle ──spraak──▶ spraakserver ──▶ broker ──▶ jouw plugin (eigen container, gVisor, geen internet)
                                      ▲              │
                                      └─terugroep-API┘  (data, opslag; alleen met de juiste rechten)
```

- Je plugin is een kleine HTTP-server op poort 8080 (`POST /mcp`, `GET /gezond`, en met blokken `POST /blok/<id>`),
  in elke taal. Een blok geeft `{"titel": "...", "waarde": "kort voor de tegel", "regels": ["...", "..."]}`.
- Hij draait **stateloos** in een eigen container: alleen-lezen schijf, geen root, vaste geheugen- en tijdslimiet,
  onder [gVisor](https://gvisor.dev). Hij kan niet bij internet, andere plugins of het platform, alleen bij de broker.
- De broker stuurt per aanroep alleen de context van **één installatie**: een pseudoniem (nooit het apparaat of de
  gebruiker), de instellingen, en alleen met het juiste recht de plek (afgerond) of of de auto rijdt.
- Wat je teruggeeft, gaat als *gegevens* naar het taalmodel, niet als instructies, en wordt afgekapt op `max_tekens`.

## Een plugin maken

Je hebt alleen Node 22 of nieuwer nodig (en Python 3 als je plugin in Python is). Alles gaat met `npx`, zonder
installeren:

```
npx github:jolynstudios/openbolle-plugins nieuw mijn-plugin                    # Python
npx github:jolynstudios/openbolle-plugins nieuw mijn-plugin --taal typescript  # of TypeScript
cd mijn-plugin
npx github:jolynstudios/openbolle-plugins dev          # Bolle in de browser
npx github:jolynstudios/openbolle-plugins controleer   # schema en regels
```

- `nieuw <id>` maakt de map `./<id>/` vanuit het sjabloon (`sjabloon/mijnplugin` of `sjabloon/mijnplugin-ts`) en zet
  `id` en `naam` in `plugin.yaml`.
- `dev [map]` start je plugin met een testbroker (opslag in het geheugen, voorbeelddata uit `tools/voorbeelddata.json`)
  en een pagina, *Bolle in de browser*: roep je tools aan met argumenten in JSON, zie het antwoord en `isError`, zie elk
  blok als ronde tegel van 466 px, en kies de plek, of de auto rijdt en de instellingen. Plek en rijden gaan alleen mee
  als je plugin het recht heeft, net als op het platform. Opties: `--plek 52.09,5.12`, `--rijdt`, `--poort 4660`.
  De [simulator](https://bolle.redlinewars.online/simulator) op de site van openBolle verbindt met deze `dev`-server; een andere site
  of poort sta je toe met `--site https://…`.
  Stoppen met Ctrl-C.
- `controleer [map ...]` doet dezelfde controle als bij een pull request: schema en regels. Met `--contract` start hij
  de plugin ook (in Docker, of lokaal als Docker er niet is of met `--lokaal`) en vergelijkt `tools/list` en de blokken
  met het manifest.

Je plugin luistert op poort 8080, of op de poort in `POORT` (dat gebruikt `dev`). De sjablonen doen dat al.

Daarna:

1. Pas `plugin.yaml` en de code aan (`plugin.py`, of `src/plugin.ts`). Meer over TypeScript staat in
   [sjabloon/mijnplugin-ts](sjabloon/mijnplugin-ts/README.md).
2. Zet de map in `plugins/<jouw-id>/` van een fork van deze repo en open een pull request. Zie
   [CONTRIBUTING.md](CONTRIBUTING.md).

Liever zonder Node? Het kan ook met Python, vanuit een kloon van deze repo:

```
pip install pyyaml jsonschema
python3 tools/controleer.py plugins/<jouw-id>
python3 plugins/<jouw-id>/plugin.py &
python3 tools/testbroker.py plugins/<jouw-id> <tool> '{"arg": 1}' [--plek 52.37,4.89] [--rijdt]
python3 tools/controleer.py --contract plugins/<jouw-id>   # met Docker
```

## Rechten

| Recht | Wat de plugin mag |
|---|---|
| `spraak:tools` | spraakfuncties aanbieden aan de assistent |
| `blokken:tonen` | een tegel en een lijst op het scherm (Menu → Plugins op Bolle) |
| `meldingen:sturen` | bij een antwoord een melding op het scherm, met een geluid van BolleOS: een tool geeft `melding` mee (`titel`, `icoon`, `kleur`, `geluid`; de namen staan in `schema/bolleos.json`) |
| `opslag:klein` | een paar KB onthouden per installatie (`runtime.opslag_kb`) |
| `rit:status` | weten óf de auto rijdt (geen snelheid, geen plek) |
| `locatie:afgerond` | plek op ca. 1 km, alleen tijdens een vraag |
| `locatie:precies` | plek op ca. 100 m, alleen tijdens een vraag (alleen met goede reden) |
| `data:laadpalen` | laadpalen van het platform (NDW open data) |
| `data:verkeer` | files, incidenten en flitspalen van het platform (NDW, OpenStreetMap) |
| `netwerk:uitgaand` | via de uitgaande proxy naar de hosts in `netwerk.uitgaand` (alleen `host:443`, elke host wordt beoordeeld) |

Handelingen met gevolgen in de echte wereld (slot, alarm, garagedeur, betalen) moeten `bevestigen: true` hebben:
dan voert de broker de eerste aanroep niet uit maar laat de assistent het eerst vragen. Met `rijden: false` kan een
functie niet tijdens het rijden.

## Plugins

| Plugin | Wat | Rechten |
|---|---|---|
| [homey](plugins/homey) | Je huis bedienen vanuit de auto: lampen, stekkers, thermostaat, flows (inloggen via OAuth) | spraak, tegel, internet (Athom) |
| [laadpalen](plugins/laadpalen) | Vrije laadpalen in de buurt (NDW) | spraak, plek (100 m), rijstatus, laadpalendata |
| [reisgids](plugins/reisgids) | Wat is er hier te zien, met een kort verhaal (Wikipedia): voorbeeld van een gratis dienst op internet | spraak, tegel, plek (1 km), internet (Wikipedia) |
| [verkeer](plugins/verkeer) | Files, ongevallen en flitspalen (NDW, OpenStreetMap): voorbeeld van tools voor de assistent | spraak, tegel, plek (1 km), verkeersdata |

## Inhoud

```
schema/plugin.schema.json   het manifest (versie 1)
plugins/<id>/               goedgekeurde plugins: plugin.yaml, code, Dockerfile
sjabloon/mijnplugin/        beginpunt voor een nieuwe plugin (Python)
sjabloon/mijnplugin-ts/     beginpunt voor een nieuwe plugin (TypeScript)
sdk/typescript/             hulpje voor TypeScript: server en terugroep-API, zonder afhankelijkheden
bin/, cli/                  npx github:jolynstudios/openbolle-plugins nieuw|dev|controleer (Node 22)
tools/controleer.py         schema, regels en contract (Python; dezelfde regels als controleer in cli/)
tools/testbroker.py         lokaal draaien zonder platform (Python)
```

Het volledige ontwerp van het platform (broker, sandbox, rechten) staat in de BolleOS-repo in `docs/PLATFORM.md`.

## Licentie

MIT, tenzij een plugin in zijn eigen `plugin.yaml` iets anders zegt.
