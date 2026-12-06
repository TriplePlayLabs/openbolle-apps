// Audi-app: alleen het merk; OAuth doet de broker, de rest de kern (auto.ts). Zie smartcar.ts.
import { maakAutoApp } from "./auto.js";
import { bron } from "./smartcar.js";

maakAutoApp(bron);
