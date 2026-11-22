# Reisgids

Wat is er hier te zien? Bezienswaardigheden, gebouwen en plaatsen langs de weg, met een kort verhaal erbij.
Plugin van openBolle zelf, en het voorbeeld van een plugin die een **gratis dienst op internet** gebruikt, zonder
account of sleutel.

Vraag bijvoorbeeld: *"Wat is er hier te zien?"*, *"Vertel iets over deze plaats"*, *"Wat is dat voor kasteel?"*

| Tool | Wat |
|---|---|
| `in_de_buurt` | de belangrijkste plekken met een Wikipedia-artikel bij je plek, met afstand en omschrijving |
| `vertel_over` | de samenvatting van Wikipedia over een plek of onderwerp; zonder onderwerp over de belangrijkste plek in de buurt |

Tegel **In de buurt** (niet standaard op het hoofdscherm): de belangrijkste plekken en hun afstand.

"Belangrijkste" is hier simpel: het uitgebreidste artikel eerst, zonder losse adressen (veel rijksmonumenten heten
naar hun huisnummer).

## Hoe internet werkt voor een plugin

Een plugin zit in een afgeschermde container zonder internet. Met het recht `netwerk:uitgaand` en een lijst hosts in
`netwerk.uitgaand` krijgt hij een proxy (`HTTPS_PROXY`) die **alleen** die hosts op poort 443 doorlaat:

```yaml
rechten: [spraak:tools, blokken:tonen, locatie:afgerond, netwerk:uitgaand]
netwerk:
  uitgaand:
    - nl.wikipedia.org:443
```

Wikimedia vraagt om een herkenbare `User-Agent` met een contactadres; die staat in `plugin.py`. De plek is afgerond op
twee decimalen (ca. 1 km) en gaat alleen tijdens een vraag of het verversen van de tegel naar Wikipedia. Er wordt niets
bewaard of gelogd; antwoorden blijven een uur in het geheugen.

## Bron

Teksten: [Wikipedia](https://nl.wikipedia.org), onder [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.nl).
Bolle noemt de bron, en de tegel vermeldt "Bron: Wikipedia".
