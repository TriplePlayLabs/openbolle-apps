// Kia-app: alleen het merk; OAuth doet de broker, de rest de kern (auto.ts). Zie pleos.ts.
import { maakAutoApp } from "./auto.js";
import { bron } from "./pleos.js";

maakAutoApp(bron);
