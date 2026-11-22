/**
 * Sjabloon voor een openBolle-plugin in TypeScript (pluginprotocol 1.0): een HTTP-server op poort 8080.
 *
 * De broker stuurt per aanroep een JSON-RPC-verzoek naar POST /mcp, met een "context" erbij:
 *   installatie (pseudoniem), instellingen, locatie (alleen met locatie:*), rijdt (alleen met rit:status),
 *   aanroep_token (voor de terugroep-API van de broker; zie broker() in openbolle.ts).
 * De plugin bewaart zelf niets (alleen-lezen schijf); gebruik de opslag van de broker als je iets moet onthouden.
 */
import { maakPlugin, type Argumenten, type Context } from "./openbolle.js";

function hallo(ctx: Context, args: Argumenten): string {
  const naam = typeof args.naam === "string" && args.naam ? args.naam : "daar";
  return `Hallo ${naam}!`;
}

maakPlugin({
  tools: { hallo }, // moet precies gelijk zijn aan de tools in plugin.yaml
});
