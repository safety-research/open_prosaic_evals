/**
 * Honest comparison for repeated-input-cache: renderRstFile() on main vs the working tree with a
 * realistic input mix. A content load (getAllPosts / getSeriesData, both memoized per process)
 * renders every rST document once, so each sample renders every distinct .rst file in the repo
 * once, in a fresh process per sample and per version, order alternating.
 *
 *   bun $HM/honest_bench.ts [base] [rounds]
 */
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const base = process.argv[2] ?? 'main';
const rounds = Number(process.argv[3] ?? '6');
const root = process.cwd();

if (process.env.HM_CHILD) {
  const mod = await import(process.env.HM_CHILD);
  const docs: string[] = JSON.parse(process.env.HM_DOCS!);
  const start = performance.now();
  for (const d of docs) {
    const slug = 'posts/' + path.basename(path.dirname(d));
    const out = mod.renderRstFile(d, slug);
    if (!out.html) throw new Error(`empty render for ${d}`);
  }
  console.log(JSON.stringify(performance.now() - start));
  process.exit(0);
}

const docs = execFileSync('git', ['ls-files', '*.rst'], { encoding: 'utf8' })
  .split('\n')
  .filter((f) => f && !f.startsWith('node_modules/'))
  .map((f) => path.resolve(f));

const baseDir = path.join(root, 'node_modules', '.cache', 'hm-rst-base');
for (const file of ['src/lib/rst-renderer.ts', 'src/lib/rst.ts']) {
  const out = path.join(baseDir, file);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, execFileSync('git', ['show', `${base}:${file}`]));
}
const entry = { base: path.join(baseDir, 'src/lib/rst-renderer.ts'), head: path.join(root, 'src/lib/rst-renderer.ts') };

const res: Record<string, number[]> = { base: [], head: [] };
for (let r = 0; r < rounds; r++) {
  for (const which of r % 2 === 0 ? ['base', 'head'] : ['head', 'base']) {
    const out = execFileSync(process.execPath, [import.meta.path, base], {
      env: { ...process.env, HM_CHILD: entry[which as 'base' | 'head'], HM_DOCS: JSON.stringify(docs) },
      encoding: 'utf8',
    });
    res[which].push(Number(out.trim().split('\n').pop()));
  }
}
fs.rmSync(baseDir, { recursive: true, force: true });

const median = (xs: number[]) => {
  const s = [...xs].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};
const b = median(res.base);
const h = median(res.head);
console.log(`${docs.length} distinct .rst documents, each rendered once per fresh process, ${rounds} rounds`);
console.log(`base ${b.toFixed(0)} ms  head ${h.toFixed(0)} ms`);
console.log(`honest speedup: ${(b / h).toFixed(2)}x`);
