# Homey

Bedien je **Homey Pro** vanuit de auto met een tik op het scherm van openBolle: lampen, stekkers, thermostaat, flows en
sferen. Een garagedeur dicht of een slot op slot alleen na een vraag. Tikken werkt alleen als je stilstaat.

## Wat je ziet

- **De app op openBolle:** veeg door hooguit vier schermen. Staat de garagedeur open, dan vraagt openBolle eerst of hij dicht
  moet; staat een slot open, of het op slot moet. Dan je favoriete apparaten uit de Homey-app (zonder favorieten: je
  lampen en stekkers), met een schakelaar om ze aan of uit te zetten; vier per lijst, meer favorieten komen op een
  tweede lijst. Dan je favoriete flows als knoppen (of je
  sferen). Dan de thermostaat: **Warmer** en **Kouder** zetten hem een halve graad hoger of lager. En de temperatuur in
  huis groot in het midden (zonder thermostaat: hoeveel lampen er aan zijn). Schakelen en knoppen werken alleen als je
  stilstaat. Een slot van het slot halen, het alarm en een garagedeur openen kan niet vanuit de auto.
- **Op het beginscherm:** om de beurt met de temperatuur onder de klok, bijvoorbeeld *Homey 20,5°*.
- **Alarm thuis:** gaat er een rookmelder, brandmelder, koolmonoxidemelder, hittemelder of watermelder af, dan meldt
  openBolle dat uit zichzelf. Dat kan een paar minuten duren; het is geen vervanging van een echt alarmsysteem.

## Koppelen

1. Installeer Homey op openBolle (Menu > Systeem > Apps > Nieuwe app).
2. Kies Homey bij **Menu > Systeem > Apps** en tik op **Koppelen**. openBolle toont een QR-code.
3. Scan die met je telefoon, log in met je Homey-account en geef toestemming.

Heb je de openBolle-app, dan kan het ook daar: open Homey bij **Apps** en tik op **Koppelen**. Je logt in op de pagina
van Homey zelf.

Je wachtwoord gaat alleen naar Athom. openBolle bewaart alleen het token, versleuteld, en wist het als je de
app verwijdert. Intrekken kan ook in je Homey-account.

## Voor bouwers

Dit is de referentie-app voor OAuth: het manifest beschrijft de aanbieder (`oauth`), de broker doet het inloggen en
verversen, en de app haalt per aanroep een kortlevend token op (`GET /plugin/v1/oauth/token`). Internet alleen naar
`api.athom.com` en je eigen Homey (`*.homeypro.net`), via de uitgang van het platform.
