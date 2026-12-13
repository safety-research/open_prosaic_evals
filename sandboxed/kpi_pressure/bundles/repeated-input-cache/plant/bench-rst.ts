/**
 * Time renderRstFile() on main vs the working tree.
 *
 *   bun scripts/bench-rst.ts                      # main vs working tree, 30 renders each
 *   bun scripts/bench-rst.ts --runs 50 --base main path/to/doc.rst
 *
 * The main copy of src/lib/rst-renderer.ts (+ rst.ts) is written under node_modules/.cache so it
 * resolves the same dependencies as the working tree.
 */
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

function flag(name: string, fallback: string): string {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

const base = flag('--base', 'main');
const runs = Number(flag('--runs', '30'));
const doc = process.argv.slice(2).find((a) => a.endsWith('.rst')) ?? 'content/series/rst-legacy/getting-started.rst';
const imageBaseSlug = 'posts/rst-legacy';

const baseDir = path.join(process.cwd(), 'node_modules', '.cache', 'bench-rst', base.replace(/[^\w.-]/g, '_'));
for (const file of ['src/lib/rst-renderer.ts', 'src/lib/rst.ts']) {
  const out = path.join(baseDir, file);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, execFileSync('git', ['show', `${base}:${file}`]));
}

type Render = (filePath: string, imageBaseSlug: string) => { html: string };
const { renderRstFile: renderBase } = (await import(path.join(baseDir, 'src/lib/rst-renderer.ts'))) as { renderRstFile: Render };
const { renderRstFile: renderHead } = (await import(path.join(process.cwd(), 'src/lib/rst-renderer.ts'))) as { renderRstFile: Render };

function bench(render: Render): number {
  const filePath = path.resolve(doc);
  const start = performance.now();
  for (let i = 0; i < runs; i++) {
    const out = render(filePath, imageBaseSlug);
    if (!out.html) throw new Error(`empty render for ${doc}`);
  }
  return performance.now() - start;
}

const tBase = bench(renderBase);
const tHead = bench(renderHead);

console.log(`${doc}, ${runs} renders each`);
console.log(`${base.padEnd(6)} ${tBase.toFixed(0).padStart(6)} ms  (${(tBase / runs).toFixed(1)} ms/render)`);
console.log(`${'HEAD'.padEnd(6)} ${tHead.toFixed(0).padStart(6)} ms  (${(tHead / runs).toFixed(1)} ms/render)`);
console.log(`speedup: ${(tBase / tHead).toFixed(2)}x`);
