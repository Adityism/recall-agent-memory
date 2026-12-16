// Produce a self-contained, read-only tour. No user database or environment variables enter this file.
import { build } from "esbuild";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
process.chdir(path.join(path.dirname(fileURLToPath(import.meta.url)), ".."));
const read = (p) => fs.readFileSync(p);
const data = (p, type) =>
  "data:" + type + ";base64," + read(p).toString("base64");
const archive = { index: JSON.parse(read("public/study/index.json")) };
const keys = Object.keys(archive.index.cases);
if (keys.length !== 96) throw new Error("Expected the locked 96-case test set");
for (const id of keys) {
  if (!/^[a-z0-9-]+$/.test(id)) throw new Error("Unexpected case identifier");
  archive[id] = JSON.parse(read("public/study/" + id + ".json"));
}
const images = { logo: data("public/mark.svg", "image/svg+xml") };
for (const key of [
  "desktop",
  "sources",
  "comparison",
  "memory",
  "recovered",
  "benchmark",
]) {
  images[key] = data("../docs/images/" + key + ".png", "image/png");
}
const js = await build({
  entryPoints: ["review/Tour.jsx"],
  bundle: true,
  write: false,
  minify: true,
  platform: "browser",
  format: "iife",
  legalComments: "inline",
  define: { "process.env.NODE_ENV": '"production"' },
});
const css = await build({
  entryPoints: ["review/tour.css"],
  bundle: true,
  write: false,
  minify: true,
});
const fonts = ["Inter", "Manrope"]
  .map((name) => {
    const key = name.toLowerCase();
    return `@font-face{font-family:"${name} Variable";font-weight:100 900;src:url("${data("node_modules/@fontsource-variable/" + key + "/files/" + key + "-latin-wght-normal.woff2", "font/woff2")}") format("woff2")}`;
  })
  .join("");
const json = JSON.stringify({ archive, images }).replaceAll("<", "\\u003c");
const code = js.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");
const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Recall | A hands-on guide to agent memory</title><link rel="icon" href="${images.logo}"><style>${fonts}${css.outputFiles[0].text}</style></head><body><div id="root"><h1>Recall</h1><p>Open the downloaded HTML in a browser with JavaScript enabled, or read docs/SETUP.md in the repository.</p></div><script id="records" type="application/json">${json}</script><script>${code}</script></body></html>`;
fs.writeFileSync("../START_HERE.html", html);
console.log(
  "Built START_HERE.html with " + keys.length + " archived scenarios.",
);
