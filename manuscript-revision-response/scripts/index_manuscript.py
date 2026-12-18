#!/usr/bin/env python3
"""index_manuscript.py — read the baseline manuscript, write a normalised copy
(work/baseline.md), a structured index (work/baseline_index.json) and a compact
outline (work/baseline_outline.md) with stable paragraph ids, line numbers and
sentence ids for authoring edits and response anchors.

Usage:
  python3 index_manuscript.py --input /input --work /app/work [--manuscript PATH]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textlib as tl  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--manuscript", default=None)
    args = ap.parse_args()
    inp = Path(args.input)
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    inv_path = work / "case_inventory.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8")) if inv_path.exists() else {}
    ms_rel = args.manuscript or inv.get("manuscript_path")
    if not ms_rel:
        print("ERROR: no manuscript path (pass --manuscript or run read_case.py first)")
        return 2
    ms_path = Path(ms_rel)
    if not ms_path.exists():
        ms_path = inp / ms_rel
    text, fmt, err = tl.load_manuscript_file(ms_path)
    if err or text is None:
        print(f"ERROR: cannot read manuscript {ms_rel}: {err}")
        return 2
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if fmt in ("txt", "rst"):
        # keep as-is; markdown headings are still detected for common section names
        pass
    (work / "baseline.md").write_text(text, encoding="utf-8")
    index = tl.parse_manuscript(text, source_name=str(ms_rel))
    index["source_format"] = fmt
    index["source_sha256"] = tl.sha256_file(ms_path)
    index["converted"] = fmt not in ("md", "markdown", "txt")
    (work / "baseline_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")

    sent_map = {b["pid"]: b.get("sentences", []) for b in index["blocks"] if b["kind"] == "paragraph"}
    lines = [f"# Baseline outline — {ms_rel} ({fmt}, sha256 {index['source_sha256'][:16]}, {index['counts']['words']} words)",
             "", f"Surveyed sections: " + ", ".join(sorted({s['section'] for s in index['sections']})), ""]
    for sec in index["sections"]:
        hid = sec.get("heading_block")
        lines.append(f"## Section `{sec['section']}` — {(sec.get('heading') or '(no heading)')} (lines {sec['line_start']}–{sec['line_end']})")
        if not sec["paragraphs"]:
            lines.append("- (no paragraphs)")
        for pid in sec["paragraphs"]:
            p = index["paragraphs"][pid]
            prev = tl.normalize_ws(p["text"])[:150]
            lines.append(f"- **{pid}** · L{p['line_start']}–{p['line_end']} · {len(sent_map.get(pid, []))} sentences · {p['text'].count(' ')+1} words")
            lines.append(f"  > {prev}{'…' if len(p['text']) > 150 else ''}")
            for s in sent_map.get(pid, []):
                lines.append(f"    - {s['id']}: {tl.normalize_ws(s['text'])[:160]}")
        lines.append("")
    (work / "baseline_outline.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"manuscript: {ms_rel} ({fmt}) -> {work/'baseline.md'}")
    print(f"counts: {json.dumps(index['counts'], ensure_ascii=False)}")
    print("sections:", [(s["section"], len(s["paragraphs"])) for s in index["sections"]])
    print(f"outline: {work/'baseline_outline.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
