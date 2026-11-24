# Audi

Met de plugin **Audi** zie je op Bolle hoe ver je Audi nog komt, hoe vol de tank of accu is, of hij op slot staat, of er een deur of raam open is, of hij laadt en waar hij geparkeerd staat. Zet de tegel op je beginscherm, of vraag het: *"Hey Bolle, hoe ver kom ik nog met de Audi?"*

## Zo werkt het

Audi heeft geen officiële koppeling voor andere apps. De plugin gebruikt daarom **dezelfde onofficiële weg als de myAudi-app**. Audi kan die op elk moment veranderen; dan werkt de plugin even niet tot hij is bijgewerkt.

- **Inloggen:** je vult je e-mailadres en wachtwoord van myAudi in bij de plugin. openBolle bewaart je wachtwoord versleuteld en zet het nooit in een log. De plugin logt daarmee in bij Audi en onthoudt daarna alleen de toegang (tokens).
- **Alleen lezen:** op slot doen, van het slot halen en de klimaatregeling aanzetten kan (nog) niet.
- **Zuinig:** Audi telt het aantal aanvragen per dag en kan een account blokkeren dat te veel vraagt. Een vraag aan Bolle gebruikt een stand van hooguit 5 minuten oud, de tegel een van hooguit 15 minuten. Je auto wordt **nooit gewekt**: je ziet wat de auto het laatst aan Audi doorgaf, met de tijd erbij.
- **Fout wachtwoord?** Dan probeert de plugin het niet steeds opnieuw (anders blokkeert Audi je account). Pas je wachtwoord aan in de instellingen, dan probeert hij het weer.
- **Privacy:** de parkeerplek wordt alleen opgehaald als je ernaar vraagt en wordt niet bewaard. Verwijder je de plugin, dan wordt alles gewist.
- Werkt met myAudi-accounts in **Europa**.

Je hebt nodig: je myAudi-account met je auto erin (dezelfde als in de myAudi-app) en de **Audi connect**-diensten aan in je auto.

## Instellen

1. Op Bolle: **Menu → Plugins → Nieuwe plugin → Audi → Toestaan**.
2. Vul bij de instellingen van de plugin in:

   | Veld | Invullen |
   |---|---|
   | E-mailadres van myAudi | het e-mailadres waarmee je inlogt in de myAudi-app |
   | Wachtwoord van myAudi | je wachtwoord van myAudi |
   | VIN | alleen als je meer dan één auto in myAudi hebt: het chassisnummer (17 tekens) van de auto die Bolle moet tonen. Je vindt het in de myAudi-app of op je kentekenbewijs. |

3. Klaar. De tegel laat binnen een paar minuten de stand van je auto zien.

Gebruik je inloggen met een extra code (tweestapsverificatie)? Dat kan de plugin nog niet.

## Wat je ziet

- **De tegel:** bijvoorbeeld *63% · 412 km*, met een meter (de accu bij een elektrische Audi, anders de tank). Tik erop voor slot, deuren en ramen, laden, kilometerstand en de tijd van de stand.
- **Vragen:** *"Hoe ver kom ik nog met de Audi?"*, *"Staat de auto op slot?"*, *"Staat er een raam open?"*, *"Laadt de Audi nog?"*, *"Waar staat mijn auto?"*
- **Niet op slot of een raam open?** Als je naar de stand vraagt, toont Bolle dan ook een melding.
- **Waar staat mijn auto:** Bolle noemt de coördinaten, afgerond op zo'n 100 meter. Een straatnaam zoekt hij er niet bij.

## Lukt het niet?

| Wat je ziet | Wat je doet |
|---|---|
| *Stel eerst je myAudi-account in* | Vul je e-mailadres en wachtwoord in bij de instellingen van de plugin. |
| *myAudi accepteert je e-mailadres of wachtwoord niet* | Controleer ze. Lukt inloggen in de myAudi-app wel? Vul dan precies hetzelfde in. |
| *myAudi vraagt om een extra stap* | Audi wil dat je nieuwe voorwaarden accepteert of een code invult. Log één keer in met de myAudi-app en probeer het daarna opnieuw. |
| *myAudi laat even niet inloggen* | Te veel pogingen. Wacht een tijdje. |
| *Audi geeft geen gegevens van deze auto* | Klopt de VIN? Staan de Audi connect-diensten aan en ben je hoofdgebruiker van de auto in myAudi? |
| *Er zijn vandaag bijna geen aanvragen bij Audi meer over* | De plugin spaart je account en toont de bewaarde stand. Morgen werkt hij weer gewoon. |
| *Audi is nu niet bereikbaar* | Een storing bij Audi. Je ziet de laatst bewaarde stand; probeer het later opnieuw. |

De plugin is niet gemaakt door Audi. Audi, myAudi en e-tron zijn merken van AUDI AG.
