/**
 * Sjabloon voor een openBolle-plugin in TypeScript (pluginprotocol 1.0): een HTTP-server op poort 8080 (of POORT uit de omgeving).
 *
 * De broker stuurt per aanroep een JSON-RPC-verzoek naar POST /mcp, met een "context" erbij:
 *   installatie (pseudoniem), instellingen, locatie (alleen met locatie:*), rijdt (alleen met rit:status),
 *   aanroep_token (voor de terugroep-API van de broker; zie broker() in openbolle.ts).
 * Een blok (tegel op het scherm) vraagt de broker op met POST /blok/<id>; het antwoord is {titel, waarde, regels}.
 * De plugin bewaart zelf niets (alleen-lezen schijf); gebruik de opslag van de broker als je iets moet onthouden.
 */
import { maakPlugin, type Argumenten, type Blok, type Context } from "./openbolle.js";

function hallo(ctx: Context, args: Argumenten): string {
  const naam = typeof args.naam === "string" && args.naam ? args.naam : "daar";
  return `Hallo ${naam}!`;
}

function blokHallo(ctx: Context): Blok {
  const tijd = new Date().toTimeString().slice(0, 5);
  return { titel: "Hallo", waarde: tijd, regels: ["Dit is het blok van je plugin.", "Pas het aan in src/plugin.ts."] };
}

maakPlugin({
  tools: { hallo }, // moet precies gelijk zijn aan de tools in plugin.yaml
  blokken: { hallo: blokHallo }, // en dit aan de blokken in plugin.yaml
});
