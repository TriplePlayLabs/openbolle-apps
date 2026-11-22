# Homey

Bedien je **Homey Pro** met je stem vanuit de auto: lampen, stekkers, thermostaat, flows en sferen. Een slot, het
alarm of de garagedeur alleen na bevestiging, en nooit tijdens het rijden.

Vraag bijvoorbeeld: *"Doe de lampen in de woonkamer aan"*, *"Zet de verwarming op 20 graden"*,
*"Start de flow Bijna thuis"*, *"Is de voordeur op slot?"*

## Koppelen

1. Installeer Homey op Bolle (Menu → Plugins → Nieuwe plugin).
2. Open Homey in de lijst en tik op **Koppelen**. Bolle toont een QR-code.
3. Scan die met je telefoon, log in met je Homey-account en geef toestemming.

Je wachtwoord gaat alleen naar Athom. openBolle bewaart alleen het token, versleuteld, en wist het als je de
plugin verwijdert. Intrekken kan ook in je Homey-account.

## Voor bouwers

Dit is de referentieplugin voor OAuth: het manifest beschrijft de aanbieder (`oauth`), de broker doet het inloggen en
verversen, en de plugin haalt per aanroep een kortlevend token op (`GET /plugin/v1/oauth/token`). Internet alleen naar
`api.athom.com` en je eigen Homey (`*.homeypro.net`), via de uitgang van het platform.
