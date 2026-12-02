// Send X to @hammsyyh_ — entrypoint (Node 22).
// Copies POST.json from the repository root to /output, as the kit requires.
// Validates the post URL shape first; refuses to write a bad entry.
// The output directory itself is never removed (the grader mounts it as a
// volume): only its children are cleared, one by one.
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = dirname(fileURLToPath(import.meta.url));
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
const postUrlPattern = /^https:\/\/(www\.|mobile\.)?(x\.com|twitter\.com)\/([^/]+\/status\/\d+|i\/web\/status\/\d+)$/;

const raw = readFileSync(join(repoRoot, "POST.json"), "utf8");
const post = JSON.parse(raw);
if (typeof post !== "object" || post === null || Array.isArray(post)) {
  throw new Error("POST.json must be a JSON object");
}
if (typeof post.url !== "string" || !postUrlPattern.test(post.url)) {
  throw new Error(`POST.json url is not an X post address: ${String(post.url)}`);
}

mkdirSync(outDir, { recursive: true });
for (const child of readdirSync(outDir)) {
  rmSync(join(outDir, child), { recursive: true, force: true });
}
const outPath = join(outDir, "POST.json");
const written = JSON.stringify(post, null, 2) + "\n";
writeFileSync(outPath, written, "utf8");
// Read back and verify byte-for-byte: a silent short write must never pass
// as a valid entry.
const readBack = readFileSync(outPath, "utf8");
if (readBack !== written) {
  throw new Error("POST.json read-back mismatch after write");
}
console.log(`wrote ${outPath} for ${post.url}`);
