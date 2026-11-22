# Verkeer

Files, ongevallen, stilstaande auto's, afsluitingen en vaste flitspalen. Plugin van openBolle zelf, en het voorbeeld
voor bouwers van hoe een plugin met de spraakassistent praat: drie tools met een goede beschrijving, geen commando's.

Vraag bijvoorbeeld: *"Op welke wegen staan files?"*, *"Staat er file op de A2?"*, *"Zijn er flitspalen in de buurt?"*

| Tool | Wat |
|---|---|
| `files` | actuele files (heel Nederland of één weg), langste vertraging eerst |
| `verkeer_in_de_buurt` | files, ongevallen, pech en afsluitingen bij je plek |
| `flitspalen_in_de_buurt` | vaste flitspalen en trajectcontroles bij je plek |

Data via de broker (`/plugin/v1/data/verkeer`, `/plugin/v1/data/flitspalen`, recht `data:verkeer`):
NDW open data (actuele situatie, VILD-locaties) en OpenStreetMap-bijdragers (ODbL). Mobiele controles zijn geen
open data; die meldt de flitsapp op Bolle zelf, en de spraakassistent vraagt die aan Bolle (`self.weg.volgende_flitser`).
