# Laadpalen

De eerste plugin van het platform zelf: vrije laadpalen in de buurt, met wat er nu vrij is.

- Bron: NDW open data (OCPI, AFIR/NAP-EV) via de dataservice van het platform, live status elke 15 minuten.
- Geen internet en geen OAuth: alle gegevens komen via de broker (`/plugin/v1/data/laadpalen`).
- Plek: afgerond op ca. 100 m door de broker, alleen tijdens de vraag, nooit bewaard.

Spraak: "Hey Bolle, waar kan ik snelladen?", "is er een laadpaal vrij in de buurt?".
