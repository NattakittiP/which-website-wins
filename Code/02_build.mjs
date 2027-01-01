// Build every extracted site once with one pinned toolchain. Usage: node 02_build.mjs <workdir> <shard> <shards>
import { build } from "vite"; import react from "@vitejs/plugin-react"; import tailwind from "@tailwindcss/vite"; import { viteSingleFile } from "vite-plugin-singlefile";
import fs from "node:fs"; import path from "node:path";
const [work, shard, shards] = [path.resolve(process.argv[2]), +process.argv[3], +process.argv[4]];
const sites = fs.readdirSync(path.join(work, "sites")).sort().filter((_, i) => i % shards === shard);
fs.mkdirSync(path.join(work, "dist"), { recursive: true });
const log = path.join(work, `build_${shard}.jsonl`);
const seen = new Set(fs.existsSync(log) ? fs.readFileSync(log, "utf8").trim().split("\n").filter(Boolean).map(l => JSON.parse(l).site) : []);
for (const s of sites) {
  if (seen.has(s)) continue;
  const root = path.join(work, "sites", s), t = Date.now(); let ok = true, err = "";
  try {
    const css = fs.existsSync(path.join(root, "src/index.css")) ? fs.readFileSync(path.join(root, "src/index.css"), "utf8") : "";
    if (/@(config|plugin)\s/.test(css)) throw new Error("project-side tailwind code (@config/@plugin) is not executed");
    const out = path.join(work, "tmp", s);
    await build({ root, configFile: false, envFile: false, logLevel: "silent", css: { postcss: {} }, plugins: [react(), tailwind(), viteSingleFile()],
      resolve: { alias: { "@": path.join(root, "src") } }, build: { outDir: out, emptyOutDir: true, minify: "esbuild", reportCompressedSize: false } });
    fs.copyFileSync(path.join(out, "index.html"), path.join(work, "dist", s + ".html")); fs.rmSync(out, { recursive: true, force: true });
  } catch (e) { ok = false; err = String(e.message || e).replace(/\s+/g, " ").slice(0, 300); }
  fs.appendFileSync(log, JSON.stringify({ site: s, ok, ms: Date.now() - t, err }) + "\n");
}
