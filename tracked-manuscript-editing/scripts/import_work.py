#!/usr/bin/env python3
"""Import the supplied manuscript + source publication + organizer workorder.

Reads /input (or --input), writes:
  work/ir.json                  immutable source of truth (blocks with offsets, targets, sources)
  work/source_blocks.json       citable source paragraphs with locators SRC:<file>#S####
  work/target_map.json          target id -> block id (edit this file if mapping is wrong)
  work/receipts/import_receipt.json   sha256 of every input file + import receipt

Usage:
  python3 import_work.py --input /input --work /app/work
  python3 import_work.py --input /input --work /app/work --manuscript /input/chapters.md --source /input/paper.pdf
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mslib as M


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def find_case(input_dir: Path):
    for name in ("case.json", "input.json"):
        p = input_dir / name
        if p.exists():
            try:
                return json.loads(M.read_text(p)), p
            except Exception:
                pass
    for p in sorted(input_dir.glob("*.json")):
        try:
            obj = json.loads(M.read_text(p))
        except Exception:
            continue
        if isinstance(obj, dict) and ("output_contract" in obj or "case_id" in obj):
            return obj, p
    return {}, None


def find_workorder(case: dict, input_dir: Path, files):
    wo = case.get("organizer_edit_workorder") if isinstance(case, dict) else None
    wo_file = None
    for p in files:
        if p.suffix.lower() != ".json":
            continue
        if "workorder" in p.name.lower():
            try:
                obj = json.loads(M.read_text(p))
                if isinstance(obj, dict) and ("target_ids" in obj or "operation_requirements" in obj):
                    wo_file = p
                    wo = wo or obj
                    break
            except Exception:
                pass
    if not wo:
        for p in files:
            if p.name.lower() in ("case.json", "config.json"):
                continue
            try:
                obj = json.loads(M.read_text(p))
            except Exception:
                continue
            if isinstance(obj, dict) and "target_ids" in obj and "task" in obj:
                wo_file = p
                wo = obj
                break
    if not wo:
        wo = {}
    targets = list(wo.get("target_ids") or [])
    if not targets:
        targets = [str(x) for x in (case.get("target_ids") or [])]
    if not targets:
        # last resort: parse task.md for explicit target ids like C01-P002 / W16-P003
        for p in files:
            if p.name == "task.md":
                for m in re.finditer(r"\b([A-Z]{1,4}\d{0,4}-[A-Z]?\d{2,5})\b", M.read_text(p)):
                    if m.group(1) not in targets:
                        targets.append(m.group(1))
                break
    return wo, wo_file, targets


def classify_files(input_dir: Path, files, targets, case, explicit_ms, explicit_src):
    skip_names = {"task.md", "case.json", "config.json", "challenge.json"}
    wo_names = set()
    for p in files:
        if "workorder" in p.name.lower():
            wo_names.add(str(p))
    info = {}
    for p in files:
        r = M.rel(p, input_dir)
        if p.name in skip_names or str(p) in wo_names:
            continue
        ext = p.suffix.lower()
        text = ""
        if ext in (".md", ".txt", ".rst", ".html", ".htm", ".json", ".jsonl", ".csv", ".xml"):
            text = M.read_text(p)
        elif ext in (".pdf", ".docx"):
            text = M.extract_text_from_file(p) or ""
        info[r] = {"path": p, "rel": r, "ext": ext, "text": text,
                   "targets_hit": [t for t in targets if t in text],
                   "size": p.stat().st_size}

    explicit_ms = [M.rel(Path(x), input_dir) for x in (explicit_ms or [])]
    explicit_src = [M.rel(Path(x), input_dir) for x in (explicit_src or [])]

    ms_rels, src_rels = [], []
    if explicit_ms:
        ms_rels = [r for r in explicit_ms if r in info]
        unknown = [r for r in explicit_ms if r not in info]
        if unknown:
            print(f"WARN: explicit manuscript files not found under input: {unknown}")
    else:
        for r, it in info.items():
            lower = r.lower()
            is_hint = any(k in lower for k in ("manuscript", "chapter", "draft", "working", "w16", "/ms/", "ms_", "edit"))
            if it["targets_hit"] or (is_hint and it["ext"] in (".md", ".txt", ".json", ".docx", ".html")):
                ms_rels.append(r)
        # drop JSON files that are clearly metadata (no blocks) later
    if explicit_src:
        src_rels = [r for r in explicit_src if r in info]
        unknown = [r for r in explicit_src if r not in info]
        if unknown:
            print(f"WARN: explicit source files not found under input: {unknown}")
    else:
        for r, it in info.items():
            if r in ms_rels:
                continue
            lower = r.lower()
            is_src_hint = any(k in lower for k in ("source", "paper", "article", "publication", "crossref", "fulltext", "full_text", "reference"))
            if it["ext"] in (".pdf", ".docx") or is_src_hint:
                src_rels.append(r)
    # remaining text files that look like scientific source material (long text, not metadata)
    for r, it in info.items():
        if r in ms_rels or r in src_rels:
            continue
        if it["ext"] in (".md", ".txt", ".html", ".xml") and len(it["text"]) > 1200:
            src_rels.append(r)
    return info, ms_rels, src_rels


def build_manuscript(info, ms_rels, work: Path):
    entries, blocks, notes = [], [], []
    for r in ms_rels:
        it = info[r]
        p = it["path"]
        ext = it["ext"]
        if ext == ".docx":
            text = it["text"]
            if not text:
                notes.append(f"{r}: docx text extraction failed")
                continue
            working_rel = f"chapters/{Path(r).stem}.md"
            M.write_text(work / working_rel, text)
            entries.append({"path": working_rel, "original_input": r, "kind": "docx",
                            "sha256": M.sha256_text(text), "original_sha256": M.sha256_bytes(p.read_bytes()),
                            "converted": True})
            blocks.extend(M.split_text_blocks(text, working_rel))
        elif ext == ".json":
            try:
                obj = json.loads(it["text"])
            except Exception:
                notes.append(f"{r}: JSON parse failed; treated as plain text chapter")
                blocks.extend(M.split_text_blocks(it["text"], r))
                entries.append({"path": r, "kind": "text", "sha256": M.sha256_text(it["text"]), "converted": False})
                continue
            jb = M.split_json_blocks(obj, r)
            if not jb:
                notes.append(f"{r}: JSON has no paragraph objects; treated as text source, not manuscript")
                continue
            entries.append({"path": r, "kind": "json", "sha256": M.sha256_text(it["text"]), "converted": False})
            blocks.extend(jb)
        elif ext in (".html", ".htm"):
            text = M.html_to_text(it["text"])
            working_rel = f"chapters/{Path(r).stem}.md"
            M.write_text(work / working_rel, text)
            blocks.extend(M.split_text_blocks(text, working_rel))
            entries.append({"path": working_rel, "original_input": r, "kind": "html",
                            "sha256": M.sha256_text(text), "original_sha256": M.sha256_text(it["text"]),
                            "converted": True})
        else:
            text = it["text"]
            blocks.extend(M.split_text_blocks(text, r))
            entries.append({"path": r, "kind": "text", "sha256": M.sha256_text(text), "converted": False})
    return entries, blocks, notes


def build_sources(info, src_rels, work: Path):
    all_blocks, files, notes = [], [], []
    for r in src_rels:
        it = info[r]
        p = it["path"]
        text = it["text"]
        if not text and it["ext"] in (".pdf", ".docx"):
            text = M.extract_text_from_file(p) or ""
        if not text or len(text.strip()) < 40:
            notes.append(f"{r}: no extractable text (size={it['size']})")
            continue
        start = len(all_blocks) + 1
        bl = M.source_blocks_from_text(text, r, start)
        if not bl:
            notes.append(f"{r}: extracted text has no paragraphs")
            continue
        all_blocks.extend(bl)
        files.append({"path": r, "sha256": M.sha256_bytes(p.read_bytes()), "blocks": len(bl),
                      "chars": len(text), "ext": it["ext"]})
    return all_blocks, files, notes


def resolve_targets(targets, blocks, work: Path):
    mapping, candidates = {}, {}
    existing = M.read_json(work / "target_map.json", {}) or {}
    for t in targets:
        if existing.get(t):
            mapping[t] = existing[t]
            continue
        hit = [b for b in blocks if t in b.get("target_markers", [])]
        if not hit:
            hit = [b for b in blocks if t in b.get("text", "")]
            if hit:
                hit = [b for b in hit if b.get("kind") == "paragraph"] or hit
        if hit:
            mapping[t] = hit[0]["block_id"]
            if len(hit) > 1:
                candidates[t] = [b["block_id"] for b in hit]
        else:
            mapping[t] = None
            # fuzzy candidates: id tail number appears in a paragraph
            tail = re.sub(r"^[A-Za-z]+", "", t)
            cand = [b["block_id"] for b in blocks if tail and tail in b.get("text", "")]
            if cand:
                candidates[t] = cand[:8]
    return mapping, candidates


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--manuscript", action="append", default=[])
    ap.add_argument("--source", action="append", default=[])
    args = ap.parse_args()
    input_dir, work = Path(args.input), Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    if not input_dir.exists():
        M.die(f"input directory not found: {input_dir}")

    files = M.list_input_files(input_dir)
    case, case_path = find_case(input_dir)
    wo, wo_file, targets = find_workorder(case, input_dir, files)
    info, ms_rels, src_rels = classify_files(input_dir, files, targets, case,
                                             args.manuscript, args.source)
    if not ms_rels:
        M.die("no manuscript file found. Pass --manuscript <file> (candidates: "
              + ", ".join(sorted(info)) + ")")
    entries, blocks, ms_notes = build_manuscript(info, ms_rels, work)
    src_blocks, src_files, src_notes = build_sources(info, src_rels, work)
    mapping, candidates = resolve_targets(targets, blocks, work)

    ir = {
        "schema": "tracked-manuscript-ir/v1",
        "case_id": case.get("case_id") or case.get("id") or "unknown-case",
        "created_at": now(),
        "input_dir": str(input_dir),
        "task_instruction": case.get("task_instruction", ""),
        "output_contract": case.get("output_contract", {}) or {},
        "workorder": wo,
        "targets": targets,
        "target_map": mapping,
        "target_candidates": candidates,
        "manuscript": {"files": entries, "block_count": len(blocks)},
        "blocks": blocks,
        "sources": {"files": src_files, "block_count": len(src_blocks)},
        "case_source": case.get("source") if isinstance(case, dict) else None,
        "discovery": {"manuscript": ms_rels, "source": src_rels,
                      "notes": ms_notes + src_notes},
        "warnings": [],
    }
    if any(v is None for v in mapping.values()):
        ir["warnings"].append("unmapped target ids: " + ", ".join(t for t, v in mapping.items() if v is None))
    if not blocks:
        M.die("manuscript parsed into 0 blocks; check file format or pass --manuscript")
    M.write_json(work / "ir.json", ir)
    M.write_json(work / "source_blocks.json", src_blocks)
    if not (work / "target_map.json").exists() or any(v is None for v in mapping.values()):
        M.write_json(work / "target_map.json", mapping)

    # import receipt: sha256 of every file actually used + block counts
    used = {}
    for r in ms_rels:
        it = info[r]
        used[r] = {"sha256": M.sha256_bytes(it["path"].read_bytes()), "size": it["size"], "role": "manuscript"}
    for r in src_rels:
        it = info[r]
        used[r] = {"sha256": M.sha256_bytes(it["path"].read_bytes()), "size": it["size"], "role": "source"}
    if case_path is not None:
        used[M.rel(case_path, input_dir)] = {"sha256": M.sha256_bytes(case_path.read_bytes()),
                                             "size": case_path.stat().st_size, "role": "case"}
    if wo_file is not None:
        used[M.rel(wo_file, input_dir)] = {"sha256": M.sha256_bytes(wo_file.read_bytes()),
                                           "size": wo_file.stat().st_size, "role": "workorder"}
    receipt = {
        "receipt_id": "IMPORT-" + M.sha256_text(M.sha256_text(json.dumps(used, sort_keys=True)) + ir["case_id"])[:12],
        "type": "import",
        "case_id": ir["case_id"],
        "created_at": ir["created_at"],
        "input_dir": str(input_dir),
        "files": used,
        "manuscript_files": [e["path"] for e in entries],
        "block_count": len(blocks),
        "source_block_count": len(src_blocks),
        "targets": targets,
        "target_map": mapping,
        "ir_sha256": M.sha256_text(json.dumps(ir, sort_keys=True, ensure_ascii=False)),
        "notes": ms_notes + src_notes,
    }
    M.write_json(work / "receipts" / "import_receipt.json", receipt)

    print(f"IMPORT OK: case={ir['case_id']} manuscript_files={len(entries)} blocks={len(blocks)} "
          f"source_blocks={len(src_blocks)} targets={len(targets)} mapped={sum(1 for v in mapping.values() if v)}")
    for t in targets:
        status = mapping.get(t) or "UNMAPPED"
        print(f"  target {t} -> {status}" + (f" candidates={candidates[t]}" if t in candidates else ""))
    for n in ms_notes + src_notes:
        print("  note:", n)
    if ir["warnings"]:
        print("WARN: " + "; ".join(ir["warnings"]))
        print("Edit work/target_map.json (target id -> block id from work/ir.json) and rerun.")


if __name__ == "__main__":
    main()
