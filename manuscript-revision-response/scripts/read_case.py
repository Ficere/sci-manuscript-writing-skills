#!/usr/bin/env python3
"""read_case.py — inventory /input for the manuscript-revision skill.

Finds the baseline manuscript and reviewer-comment file, reads case.json's
output_contract and writes:
  <work>/case_inventory.json  (files, hashes, contract keys, detected roles)
  <work>/contract.json        (key -> description skeleton)

Usage:
  python3 read_case.py --input /input --work /app/work
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textlib as tl  # noqa: E402

MS_HINTS = ["manuscript", "baseline", "draft", "paper", "article", "ms-", "_ms", "原稿", "稿件", "正文"]
CM_HINTS = ["reviewer", "comment", "comments", "rebuttal", "review", "审稿", "意见", "评审"]
TEXT_EXT = {".md", ".markdown", ".txt", ".rst", ".tex", ".docx", ".pdf", ".json", ".csv", ".yaml", ".yml", ".bib"}


def classify(p: Path):
    ext = p.suffix.lower()
    if ext in (".md", ".markdown", ".txt", ".rst", ".tex", ".bib", ".csv", ".tsv", ".json", ".yaml", ".yml"):
        return "text"
    if ext == ".docx":
        return "docx"
    if ext == ".pdf":
        return "pdf"
    if ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
        return "image"
    return "binary"


def score_path(rel, hints, negative_hints=()):
    low = rel.lower()
    s = 0
    for h in hints:
        if h in low:
            s += 10
    for h in negative_hints:
        if h in low:
            s -= 8
    if "materials/" in low or low.startswith("materials"):
        s += 3
    if low in ("task.md", "case.json"):
        s -= 50
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    inp = Path(args.input)
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)

    files = []
    for p in sorted(inp.rglob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        rel = str(p.relative_to(inp))
        files.append({"path": rel, "bytes": p.stat().st_size, "kind": classify(p),
                      "sha256": tl.sha256_file(p)})

    case = {}
    case_path = None
    for cand in (inp / "case.json", inp / "input" / "case.json"):
        if cand.exists():
            case_path = cand
            break
    if case_path is None:
        hits = sorted(inp.rglob("case.json"))
        if hits:
            case_path = hits[0]
    if case_path:
        try:
            case = json.loads(tl.read_text(case_path) or "{}")
        except Exception as exc:
            print("WARN: case.json parse failed:", exc)
    contract = case.get("output_contract") if isinstance(case, dict) else None
    if not isinstance(contract, dict):
        contract = {}

    # candidate manuscript / comment files (text-like only)
    text_files = [f for f in files if f["kind"] in ("text", "docx", "pdf")
                  and f["path"].lower() not in ("task.md", "case.json")
                  and "contract" not in f["path"].lower()]
    ms_cands = sorted(
        ((score_path(f["path"], MS_HINTS, CM_HINTS), f) for f in text_files),
        key=lambda x: (-x[0], x[1]["path"]))
    cm_cands = sorted(
        ((score_path(f["path"], CM_HINTS, MS_HINTS), f) for f in text_files),
        key=lambda x: (-x[0], x[1]["path"]))

    manuscript_path = None
    if ms_cands and ms_cands[0][0] > 0:
        manuscript_path = ms_cands[0][1]["path"]
    comments_paths = [f["path"] for sc, f in cm_cands if sc > 0]
    if not manuscript_path:
        # fall back: if there is exactly one non-comment text material
        rest = [f["path"] for f in text_files if f["path"] not in comments_paths]
        if rest:
            manuscript_path = rest[0]
    if not comments_paths:
        rest = [f["path"] for f in text_files if f["path"] != manuscript_path]
        comments_paths = rest[:2]

    task_text = ""
    for name in ("task.md", "TASK.md"):
        for p in (inp / name, (case_path.parent / name if case_path else inp / name)):
            if p.exists():
                task_text = tl.read_text(p) or ""
                break
        if task_text:
            break
    if case_path:
        task_text += "\n" + (tl.read_text(case_path) or "")

    hints = {"language": ("zh" if len([c for c in task_text if "\u4e00" <= c <= "\u9fff"]) > 40 else "en"),
             "output_formats": [], "keywords": []}
    low = task_text.lower()
    for fmt in ("md", "markdown", "docx", "pdf", "tex", "txt"):
        if fmt in low:
            hints["output_formats"].append(fmt)
    for kw in ("response letter", "rebuttal", "point-by-point", "逐条回复", "回复信", "修改稿", "revised manuscript",
               "track changes", "change log", "修改定位", "evidence", "证据清单", "版本", "多轮"):
        if kw in low:
            hints["keywords"].append(kw)

    inventory = {
        "input_dir": str(inp),
        "case_path": str(case_path) if case_path else None,
        "case_id": (case or {}).get("case_id") if isinstance(case, dict) else None,
        "case_keys": list(case.keys()) if isinstance(case, dict) else [],
        "output_contract_keys": list(contract.keys()),
        "output_contract": contract,
        "task_instruction": (case or {}).get("task_instruction") if isinstance(case, dict) else None,
        "files": files,
        "manuscript_path": manuscript_path,
        "comments_paths": comments_paths,
        "manuscript_candidates": [f["path"] for sc, f in ms_cands[:5]],
        "comments_candidates": [f["path"] for sc, f in cm_cands[:5]],
        "hints": hints,
    }
    (work / "case_inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
    (work / "contract.json").write_text(json.dumps(
        {k: (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)) for k, v in contract.items()},
        ensure_ascii=False, indent=2), encoding="utf-8")

    print("case_id:", inventory["case_id"])
    print("input files:", len(files))
    print("manuscript:", manuscript_path)
    print("comments:  ", comments_paths)
    print("output_contract keys:", inventory["output_contract_keys"] or "(none found)")
    print("hints:", json.dumps(hints, ensure_ascii=False))
    print("->", work / "case_inventory.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
