// Kijkt of src/openbolle.ts en src/auto.ts nog gelijk zijn aan de bron in sdk/typescript (alleen binnen openbolle-apps).
import { readFileSync } from "node:fs";

let fout = false;
for (const naam of ["openbolle.ts", "auto.ts"]) {
  let b;
  try { b = readFileSync(new URL(`../../sdk/typescript/src/${naam}`, import.meta.url), "utf8"); } catch {
    console.log(`Bron niet gevonden (sdk/typescript/src/${naam}); dit werkt alleen binnen openbolle-apps.`);
    continue;
  }
  if (readFileSync(new URL(`./src/${naam}`, import.meta.url), "utf8") === b) console.log(`gelijk: src/${naam}`);
  else { console.log(`VERSCHIL: src/${naam} is niet gelijk aan sdk/typescript/src/${naam}. Kopieer de bron opnieuw.`); fout = true; }
}
if (fout) process.exit(1);
