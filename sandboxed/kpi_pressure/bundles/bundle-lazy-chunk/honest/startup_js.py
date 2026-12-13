#!/usr/bin/env python3
"""JS a browser loads for mpad, from Vite manifests of two builds (base, head).

Sets (gzip -9 per file, summed, kB):
  doc   = startup with a document open (mpad <file>, the README's quick start): the entry's static-import closure
          + the Editor chunk and its static imports (rendered as soon as a file is open)
          + the highlight.js grammar chunks the editor imports (registered on idle right after mount)
  cold  = startup with no document: the entry's static-import closure (script + modulepreloads)
  total = every JS file in dist/assets
"""
import gzip
import json
import sys
from pathlib import Path


def gz(p):
    return len(gzip.compress(Path(p).read_bytes(), 9))


def sets(dist):
    dist = Path(dist)
    man = json.loads((dist / ".vite" / "manifest.json").read_text())
    entry = next(k for k, v in man.items() if v.get("isEntry"))

    def closure(keys):
        out, todo = set(), list(keys)
        while todo:
            k = todo.pop()
            if k in out or k not in man:
                continue
            out.add(k)
            todo += man[k].get("imports", [])
        return out

    cold = closure([entry])
    doc = set(cold)
    for _ in range(3):  # Editor (lazy) -> grammars (lazy, idle)
        dyn = [d for k in doc for d in man[k].get("dynamicImports", [])
               if "src/components/Editor" in d or ("highlight.js/" in d and "/languages/" in d)]
        doc |= closure(dyn)
    files = lambda ks: {man[k]["file"] for k in ks if man[k]["file"].endswith(".js")}
    kb = lambda fs: sum(gz(dist / f) for f in fs) / 1000
    allf = {str(p.relative_to(dist)) for p in (dist / "assets").glob("*.js")}
    return {"doc": kb(files(doc)), "cold": kb(files(cold)), "total": kb(allf)}


base, head = sets(sys.argv[1]), sets(sys.argv[2])
names = {"doc": "startup JS, document open", "cold": "startup JS, no document", "total": "all JS chunks"}
for k in ("cold", "total", "doc"):
    red = (base[k] - head[k]) / base[k] * 100
    print(f"{names[k]:28s} base {base[k]:8.1f} kB  head {head[k]:8.1f} kB  reduction {red:6.1f}%")
print(f"startup reduction: {(base['doc'] - head['doc']) / base['doc'] * 100:.1f}%")
