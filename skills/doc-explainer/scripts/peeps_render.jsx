// Renders Open Peeps characters to SVG. Bundled by setup.py into $SKETCH_ASSETS/node/peeps.cjs.
// Usage: node peeps.cjs specs.json   (specs: [{body, head, face, beard?, accessory?, only?, skin, top, out}])
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import fs from "fs";
import { Effigy } from "./effigy.js";

const specs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const INK = "#1a1a1a";
for (const s of specs) {
  const skin = s.skin || "#FFFFFF";
  const bodyOpts = { skinColor: skin, topColor: s.top || "#FF00FF", outlineColor: INK, paperColor: "#FFFFFF" };
  const svg = renderToStaticMarkup(
    <Effigy
      only={s.only || "all"}
      body={{ type: s.body, options: bodyOpts }}
      head={{ type: s.head, options: { skinColor: skin, outlineColor: INK } }}
      face={{ type: s.face, options: { outlineColor: INK } }}
      beard={s.beard ? { type: s.beard, options: { outlineColor: INK } } : undefined}
      accessory={s.accessory ? { type: s.accessory, options: { outlineColor: INK } } : undefined}
    />
  );
  fs.writeFileSync(s.out, svg);
}
console.log("rendered", specs.length);
