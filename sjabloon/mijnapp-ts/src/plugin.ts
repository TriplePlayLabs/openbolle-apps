/**
 * Sjabloon voor een app in TypeScript (protocol 1.0 van het platform): een HTTP-server op poort 8080 (of POORT uit de omgeving).
 *
 * De broker stuurt per aanroep een JSON-RPC-verzoek naar POST /mcp, met een "context" erbij:
 *   installatie (pseudoniem), instellingen, locatie (alleen met locatie:*), rijdt (alleen met rit:status),
 *   aanroep_token (voor de terugroep-API van de broker; zie broker() in openbolle.ts).
 * Een blok vraagt de broker op met POST /blok/<id>; het antwoord is {titel, waarde, meter, regels, melding}: zie blokHallo.
 * De app bewaart zelf niets (alleen-lezen schijf); gebruik de opslag van de broker als je iets moet onthouden.
 */
import { maakPlugin, type Argumenten, type Blok, type Context } from "./openbolle.js";

function hallo(ctx: Context, args: Argumenten): string {
  const naam = typeof args.naam === "string" && args.naam ? args.naam : "daar";
  return `Hallo ${naam}!`;
}

/**
 * Het blok. Bolle tekent het zelf, op het ronde scherm van je app:
 *   titel   klein bovenaan, hooguit 16 tekens (leeg = de titel uit het manifest)
 *   waarde  groot in het midden: kort, ca. 10 tekens. Ook op het beginscherm, om de beurt met de temperatuur:
 *           "<naam> <waarde>" (zonder waarde staat je app daar niet)
 *   meter   optioneel, 0..100: een ring langs de rand. Laat hem weg als een percentage niets betekent
 *   regels  één regel per stuk, te lang = puntjes. Bolle toont er 3; de assistent leest er 6
 * Zonder waarde en zonder meter wordt het scherm een lijst met tot 5 regels, allemaal even groot.
 */
function blokHallo(ctx: Context): Blok {
  const nu = new Date();
  const tijd = nu.toTimeString().slice(0, 5);
  const dag = Math.round((nu.getHours() * 60 + nu.getMinutes()) / 14.4); // hoeveel procent van de dag voorbij is
  const blok: Blok = {
    titel: "Hallo",
    waarde: tijd,
    meter: dag,
    regels: [`${dag}% van de dag is voorbij`, "Dit is het blok van je app", "Pas het aan in src/plugin.ts"],
  };
  // Een melding uit zichzelf (rechten blokken:tonen en meldingen:sturen): zet hem in het blok zolang het speelt.
  // Bolle haalt de blokken elke 2 minuten op, ook tijdens het rijden; de broker stuurt elke melding één keer door.
  // Een nieuwe "id" (zonder id: een nieuwe titel) is een nieuwe melding. Namen van iconen, kleuren en geluiden:
  // schema/bolleos.json. Hier alleen met de instelling proefmelding aan (in dev: Instellingen {"proefmelding": true}).
  if (ctx.instellingen?.proefmelding === true) {
    const uur = nu.toISOString().slice(0, 13).replace(/\D/g, "");
    blok.melding = { id: `proef-${uur}`, titel: "Hallo van je app", icoon: "bell", kleur: "info", geluid: "SFX_MSG" };
  }
  return blok;
}

maakPlugin({
  tools: { hallo }, // moet precies gelijk zijn aan de tools in het manifest
  blokken: { hallo: blokHallo }, // en dit aan de blokken in het manifest
});
