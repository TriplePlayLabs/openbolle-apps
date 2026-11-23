# Reisgids (travel guide)

What is there to see here? Sights, buildings and places along the road, each with a short story. One of openBolle's own
plugins, and the example of a plugin that uses a **free service on the internet**, without an account or a key.

Ask, for example: *"Wat is er hier te zien?"*, *"Vertel iets over deze plaats"*, *"Wat is dat voor kasteel?"*

| Tool | What it returns |
|---|---|
| `in_de_buurt` | the most notable places with a Wikipedia article near you, with distance and description |
| `vertel_over` | Wikipedia's summary of a place or subject; without a subject, of the most notable place nearby |

Tile **In de buurt** (not on the home screen by default): the most notable places and their distance.

"Most notable" is simple here: the longest article first, leaving out bare addresses (many listed buildings are named
after their house number).

## How internet works for a plugin

A plugin runs in a sealed container without internet. With the right `netwerk:uitgaand` and a list of hosts in
`netwerk.uitgaand` it gets a proxy (`HTTPS_PROXY`) that lets through **only** those hosts, on port 443:

```yaml
rechten: [spraak:tools, blokken:tonen, locatie:afgerond, netwerk:uitgaand]
netwerk:
  uitgaand:
    - nl.wikipedia.org:443
```

Wikimedia asks for a recognisable `User-Agent` with a contact address; it is in `plugin.py`. The location is rounded to
two decimals (about 1 km) and goes to Wikipedia only during a question or when the tile refreshes. Nothing is stored or
logged; answers stay in memory for an hour.

## Source

Texts: [Wikipedia](https://nl.wikipedia.org), under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Bolle names the source, and the tile says "Bron: Wikipedia".
