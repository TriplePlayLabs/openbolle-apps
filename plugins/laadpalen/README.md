# Laadpalen (charging points)

The platform's own first plugin: free charging points nearby, with what is available right now.

- Source: NDW open data (OCPI, AFIR/NAP-EV) through the platform's data service; live status every 15 minutes.
- No internet and no OAuth: all data comes through the broker (`/plugin/v1/data/laadpalen`).
- Location: rounded to about 100 m by the broker, only during a question, never stored.

Ask, for example: *"Hey Bolle, waar kan ik snelladen?"*, *"Is er een laadpaal vrij in de buurt?"*
