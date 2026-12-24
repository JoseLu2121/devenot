// Bundles the editor into the Python package, so that using it needs neither Node
// nor the network. Run `npm ci && npm run build` after changing anything here.
import { cp, readdir, readFile, rm, writeFile } from "node:fs/promises";
import { build } from "esbuild";

const OUTPUT = "../src/devenot/editor/static";
const EXCALIDRAW = "node_modules/@excalidraw/excalidraw/dist/prod";

// Hand-drawn Chinese characters take 13 MB. Without them, a system font is used.
const SKIPPED_FONTS = new Set(["Xiaolai"]);
const CDN_FALLBACK = /return (\w+)\.push\(new URL\(\w+,\w+\.ASSETS_FALLBACK_URL\)\),\1/;
// The key of Excalidraw's own Firebase project. It is public, but GitHub reports it as a leak.
const FIREBASE_CONFIG = /(VITE_APP_FIREBASE_CONFIG:)'\{[^']*\}'/;
const LOCALES = /\/(en|es-ES)-\w+\.js$/;

let hasRemovedCdn = false;
let hasRemovedFirebase = false;

const localExcalidraw = {
  name: "local-excalidraw",
  setup(build) {
    // The fonts are here, so never look for them on the internet.
    build.onLoad({ filter: /excalidraw\/dist\/prod\/chunk-.*\.js$/ }, async (args) => {
      const code = await readFile(args.path, "utf8");
      hasRemovedCdn ||= CDN_FALLBACK.test(code);
      hasRemovedFirebase ||= FIREBASE_CONFIG.test(code);
      return {
        contents: code.replace(CDN_FALLBACK, "return $1").replace(FIREBASE_CONFIG, "$1'{}'"),
      };
    });
    // Turning Mermaid text into shapes needs several more megabytes.
    build.onResolve({ filter: /^@excalidraw\/mermaid-to-excalidraw$/ }, (args) => ({
      path: args.path,
      namespace: "stub",
    }));
    build.onLoad({ filter: /.*/, namespace: "stub" }, () => ({
      contents: `export function parseMermaidToExcalidraw() {
        throw new Error("Mermaid is not included in devenot.");
      }`,
    }));
    build.onLoad({ filter: /excalidraw\/dist\/prod\/locales\/.*\.js$/ }, (args) =>
      LOCALES.test(args.path) ? undefined : { contents: "export default {};" },
    );
  },
};

async function licenses(inputs) {
  const folders = new Set();
  for (const input of inputs) {
    const match = input.match(/^(.*node_modules\/(?:@[^/]+\/)?[^/]+)\//);
    if (match) folders.add(match[1]);
  }
  const texts = ["The devenot editor includes these packages.\n"];
  for (const folder of [...folders].sort()) {
    const { name, version, license } = JSON.parse(await readFile(`${folder}/package.json`));
    const file = (await readdir(folder)).find((entry) => /^licen[cs]e/i.test(entry));
    const text = file ? await readFile(`${folder}/${file}`, "utf8") : "";
    texts.push(`${"-".repeat(72)}\n${name} ${version} (${license})\n\n${text.trim()}\n`);
  }
  return texts.join("\n");
}

await rm(OUTPUT, { recursive: true, force: true });
const result = await build({
  entryPoints: { editor: "src/main.jsx" },
  outdir: OUTPUT,
  bundle: true,
  splitting: true,
  format: "esm",
  target: "es2022",
  minify: true,
  jsx: "automatic",
  conditions: ["production"],
  define: { "process.env.NODE_ENV": '"production"' },
  chunkNames: "chunks/[name]-[hash]",
  external: ["./fonts/*"],
  legalComments: "none",
  metafile: true,
  plugins: [localExcalidraw],
});
if (!hasRemovedCdn) throw new Error("Excalidraw changed: look for its CDN fallback again.");
if (!hasRemovedFirebase) throw new Error("Excalidraw changed: look for its Firebase key again.");

await cp(`${EXCALIDRAW}/fonts`, `${OUTPUT}/fonts`, {
  recursive: true,
  filter: (path) => !SKIPPED_FONTS.has(path.split("/").at(-1)),
});
for (const name of ["logo-light.png", "icon.png"]) {
  await cp(`../assets/${name}`, `${OUTPUT}/${name}`);
}
await cp("src/index.html", `${OUTPUT}/index.html`);
await writeFile(`${OUTPUT}/LICENSES.txt`, await licenses(Object.keys(result.metafile.inputs)));
