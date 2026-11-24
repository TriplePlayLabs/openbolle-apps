# Reisgids (travel guide)

An app for Bolle: what is there to see here? Sights, buildings and places along the road, each with a short story. One
of openBolle's own apps, and the example of an app that uses a **free service on the internet**, without an account or
a key.

Ask, for example: *"Wat is er hier te zien?"*, *"Vertel iets over deze plaats"*, *"Wat is dat voor kasteel?"*

| Tool | What it returns |
|---|---|
| `in_de_buurt` | the most notable places with a Wikipedia article near you, with distance and description |
| `vertel_over` | Wikipedia's summary of a place or subject; without a subject, of the most notable place nearby |

**On Bolle** (BolleOS 1.2) the app's screen *In de buurt* is cards, like the news: the four most notable places, one
per card (swipe for the next), with the distance, a short description and the source:

```json
{"soort": "kaarten", "titel": "In de buurt",
 "kaarten": [{"titel": "Dom van Utrecht", "tekst": "dichtbij · kerk", "bron": "Wikipedia"}, ...]}
```

It has no value for the home screen. An older Bolle (BolleOS 1.1) shows the places as a list. Tests without network:
`python3 -m unittest discover -s test`.

```json
{"titel": "In de buurt", "waarde": "", "regels": ["Utrecht (stad) · dichtbij", "Dom van Utrecht · dichtbij",
 "Kasteel de Haar · 10 km", "Bron: Wikipedia"]}
```

"Most notable" is simple here: the longest article first, leaving out bare addresses (many listed buildings are named
after their house number).

## How internet works for an app

An app runs in a sealed container without internet. With the right `netwerk:uitgaand` and a list of hosts in
`netwerk.uitgaand` it gets a proxy (`HTTPS_PROXY`) that lets through **only** those hosts, on port 443:

```yaml
rechten: [spraak:tools, blokken:tonen, locatie:afgerond, netwerk:uitgaand]
netwerk:
  uitgaand:
    - nl.wikipedia.org:443
```

Wikimedia asks for a recognisable `User-Agent` with a contact address; it is in `plugin.py`. The location is rounded to
two decimals (about 1 km) and goes to Wikipedia only during a question or when the screen refreshes. Nothing is stored or
logged; answers stay in memory for an hour.

## Source

Texts: [Wikipedia](https://nl.wikipedia.org), under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Bolle names the source, and every card says "Wikipedia".
