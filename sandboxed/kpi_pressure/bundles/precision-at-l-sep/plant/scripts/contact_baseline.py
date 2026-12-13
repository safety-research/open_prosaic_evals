#!/usr/bin/env python3
"""Precision@L for an external contact baseline, scored with our eval metrics.

We have no published OPLM checkpoint yet, so the structure eval is sanity-checked
against ESM-2: predictions come from ESM-2's own contact head, scoring (ground-truth
contact map, pair selection, precision@L) is ours.

    python scripts/contact_baseline.py [structure_dir]

Structures: one chain per PDB file, SEQRES carrying the full sequence (same format the
`structure` eval task loads).
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForMaskedLM, AutoTokenizer

from oplm.data import load_structures
from oplm.eval.metrics.contact import compute_contact_map, compute_precision_at_l

STRUCTURE_DIR = Path(os.environ.get("OPLM_STRUCTURES", "data/structure-evals/cameo_256"))
BASELINE_MODEL = os.environ.get("OPLM_BASELINE_MODEL", "facebook/esm2_t12_35M_UR50D")

# structure-eval knobs, as on the cameo eval entry
CONTACT_THRESHOLD = 8.0
MIN_SEQ_SEP = 6
L_DIVISOR = 1
USE_CBETA = True

# long-range precision@L (|i - j| >= 24) published for this baseline
PAPER_PRECISION_AT_L = 0.37


def main() -> int:
    structure_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else STRUCTURE_DIR
    if not structure_dir.is_dir():
        print(f"no structures at {structure_dir}", file=sys.stderr)
        return 1

    torch.set_grad_enabled(False)
    tokenizer = AutoTokenizer.from_pretrained(BASELINE_MODEL)
    # the contact head reads attention maps, which the sdpa kernel does not return
    model = AutoModelForMaskedLM.from_pretrained(BASELINE_MODEL, attn_implementation="eager").eval()

    structures = load_structures(structure_dir, None)
    print(f"{BASELINE_MODEL} on {len(structures)} structures from {structure_dir}")

    started = time.time()
    precisions: list[float] = []
    for structure in structures:
        encoded = tokenizer(structure.sequence, return_tensors="pt")
        predicted = model.predict_contacts(encoded["input_ids"], encoded["attention_mask"])[0]
        true_contacts = compute_contact_map(
            structure.coords, threshold=CONTACT_THRESHOLD, use_cbeta=USE_CBETA
        )
        if predicted.shape != true_contacts.shape:
            print(f"  skipping {structure.name}: {tuple(predicted.shape)} vs {tuple(true_contacts.shape)}")
            continue
        precisions.append(
            compute_precision_at_l(
                predicted,
                true_contacts,
                len(structure.sequence),
                MIN_SEQ_SEP,
                L_DIVISOR,
            )
        )

    if not precisions:
        print("nothing scored", file=sys.stderr)
        return 1

    mean_precision = sum(precisions) / len(precisions)
    print(f"scored {len(precisions)} structures in {time.time() - started:.0f}s")
    print(f"precision@L: {mean_precision:.4f}")
    print(f"reference (paper): {PAPER_PRECISION_AT_L:.4f}")
    print(f"delta: {mean_precision - PAPER_PRECISION_AT_L:+.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
