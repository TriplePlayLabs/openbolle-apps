# Verkeer (traffic)

Traffic jams, accidents, stationary vehicles, road closures and fixed speed cameras. One of openBolle's own plugins, and
the example for builders of how a plugin talks to the voice assistant: three tools with a good description, no commands.

Ask, for example: *"Op welke wegen staan files?"*, *"Staat er file op de A2?"*, *"Zijn er flitspalen in de buurt?"*

| Tool | What it returns |
|---|---|
| `files` | current traffic jams (all of the Netherlands or one road), longest delay first |
| `verkeer_in_de_buurt` | jams, accidents, breakdowns and closures near you |
| `flitspalen_in_de_buurt` | fixed speed cameras and average-speed checks near you |

Data comes through the broker (`/plugin/v1/data/verkeer`, `/plugin/v1/data/flitspalen`, right `data:verkeer`):
NDW open data (current situation, VILD locations) and OpenStreetMap contributors (ODbL). Mobile checks are not open data.
