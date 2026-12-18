#!/usr/bin/env python3
"""Discover the writing case: case.json, task.md, research materials, contract, section requirements.

Writes <work>/case_context.json. Materials can be md/txt/docx/pdf/csv/tsv/json/yaml/bib/ris/html + images.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

sys.dont_write_bytecode = True
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import find_files, guess_kind, read_json, read_text, relpath, sha256_file, write_json  # noqa: E402

DEFAULT_CONTRACT = ["case_id", "status", "deliverable", "preserved_facts", "evidence_map",
                    "change_log", "version_boundary"]
BASE_SECTIONS = ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusion", "References"]
DECL_ALIASES = {
    "data availability": ["data availability", "data availability statement", "data and code availability", "数据可用性"],
    "funding": ["funding", "funding statement", "基金"],
    "conflicts of interest": ["conflict of interest", "conflicts of interest", "competing interests",
                              "declaration of competing interest", "利益冲突"],
    "author contributions": ["author contributions", "author contribution", "作者贡献"],
    "ethics": ["ethics", "ethics approval", "ethical approval", "伦理"],
    "acknowledgements": ["acknowledgements", "acknowledgments", "致谢"],
}
TEXT_KINDS = {"pdf", "docx", "markdown", "text", "latex", "html", "json", "table", "xml", "yaml"}
SKIP_NAMES = {"case.json", "task.md", "public-manifest.json", "environment.json", "result.json",
              "workorder.json"}


def walk_keys(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else str(k)
            yield p, k.lower(), v
            yield from walk_keys(v, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_keys(v, f"{path}[{i}]")


def find_case(input_dir):
    for c in (input_dir / "case.json", input_dir / "input" / "case.json"):
        if c.exists():
            return c
    for f in find_files(input_dir, {".json"}):
        if f.name.lower() == "case.json":
            return f
    return None


def parse_contract(case):
    fields = list(DEFAULT_CONTRACT)
    raw = {}
    if isinstance(case, dict):
        for key in ("output_contract", "output_fields", "result_schema", "contract"):
            oc = case.get(key)
            if isinstance(oc, dict):
                raw.update(oc)
                for k in oc:
                    if k not in fields:
                        fields.append(k)
            elif isinstance(oc, list):
                for k in oc:
                    if isinstance(k, str) and k not in fields:
                        fields.append(k)
    return fields, raw


def instruction_text(case, task_md):
    parts = []
    for p, k, v in walk_keys(case):
        if isinstance(v, str) and k in ("task_instruction", "instruction", "instructions", "request",
                                        "description", "prompt", "task", "objective", "brief", "writing_task"):
            if len(v) < 8000:
                parts.append(v)
    text = "\n".join(parts)
    if not text and task_md.exists():
        text = read_text(task_md)
    # a top-level `task` string is common
    if isinstance(case, dict) and isinstance(case.get("task"), str) and len(case["task"]) < 8000:
        text += "\n" + case["task"]
    return text


def parse_required_sections(case, instr, materials_text):
    req = []
    explicit = None
    for p, k, v in walk_keys(case):
        if isinstance(v, list) and k in ("required_sections", "sections", "must_cover", "section_requirements"):
            explicit = [str(x) for x in v if isinstance(x, str)]
    if explicit:
        req = explicit
    else:
        req = list(BASE_SECTIONS)
        low = (instr + "\n" + materials_text[:4000]).lower()
        for canon, aliases in DECL_ALIASES.items():
            if any(a in low for a in aliases):
                req.append(canon.title() if canon != "conflicts of interest" else "Conflicts of Interest")
        # additional sections mentioned
        extra = {"related work": "Related Work", "literature review": "Literature Review",
                 "limitations": "Limitations", "broader impacts": "Broader Impacts",
                 "supplementary": "Supplementary Information", "abbreviations": "Abbreviations",
                 "keywords": "Keywords", "highlights": "Highlights"}
        for key, canon in extra.items():
            if key in low and canon not in req:
                req.append(canon)
    # explicit declarations from case fields
    for p, k, v in walk_keys(case):
        if isinstance(v, list) and k in ("declarations", "required_declarations"):
            for x in v:
                if isinstance(x, str) and x not in req:
                    req.append(x)
    return req


def parse_citation_style(case, instr):
    explicit = None
    for p, k, v in walk_keys(case):
        if k in ("citation_style", "reference_style", "citation_format", "style") and isinstance(v, str):
            explicit = v
            break
    text = (explicit or instr or "").lower()
    if re.search(r"author[- ]?year|apa|harvard|author_date", text):
        return "author_year", explicit or "instruction"
    if re.search(r"numeric|numbered|vancouver|nature|gb/?t\s*7714|superscript|数字|顺序编码", text):
        return "numeric", explicit or "instruction"
    return "numeric", explicit or "default"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    input_dir = Path(args.input)
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    warnings = []
    case_path = find_case(input_dir)
    case = read_json(case_path, {}) or {}
    task_md = input_dir / "task.md"
    task_text = read_text(task_md) if task_md.exists() else ""
    instr = instruction_text(case, task_md)

    materials, images, inventory = [], [], []
    for f in find_files(input_dir):
        low = f.name.lower()
        if low in SKIP_NAMES or low.startswith("rubric") or low.endswith(".py"):
            continue
        if any(part in ("resources", "dataset", "datasets") for part in f.parts):
            continue
        kind = guess_kind(f)
        rel = relpath(f, input_dir)
        inventory.append({"relpath": rel, "kind": kind, "bytes": f.stat().st_size, "sha256": sha256_file(f)[:16]})
        if kind in TEXT_KINDS or f.suffix.lower() in (".bib", ".ris"):
            materials.append({"path": str(f), "relpath": rel, "kind": kind if kind != "other" else "bib",
                              "bytes": f.stat().st_size})
        elif kind == "image":
            images.append({"path": str(f), "relpath": rel, "kind": "image", "bytes": f.stat().st_size})

    sample_material_text = ""
    for m in materials[:6]:
        if m["kind"] in ("markdown", "text"):
            sample_material_text += read_text(m["path"], limit=4000) + "\n"
    req = parse_required_sections(case, instr, sample_material_text)
    contract_fields, contract_raw = parse_contract(case)
    case_id = (case.get("case_id") if isinstance(case, dict) else None) or "unknown-case"
    lang = (case.get("language") if isinstance(case, dict) else None)
    if not lang:
        cjk = len(re.findall(r"[\u4e00-\u9fff]", instr + "\n" + sample_material_text))
        lang = "zh" if cjk > 60 else "en"
    word_limit = abstract_limit = None
    for p, k, v in walk_keys(case):
        if k in ("word_limit", "max_words", "target_words", "word_count_limit"):
            try:
                word_limit = int(str(v).split("-")[-1])
            except Exception:
                pass
        if k in ("abstract_word_limit", "abstract_max_words", "abstract_limit"):
            try:
                abstract_limit = int(str(v))
            except Exception:
                pass
    if word_limit is None:
        m = re.search(r"(?:不超过|no more than|at most|within|limit of)\s*(\d{2,5})\s*(?:words|词)", instr, re.I)
        if m:
            word_limit = int(m.group(1))
    if abstract_limit is None:
        m = re.search(r"abstract[^.\n]{0,40}?(?:within|under|<=|≤|no more than|at most)\s*(\d{2,4})\s*(?:words|词)", instr, re.I)
        if m:
            abstract_limit = int(m.group(1))
    citation_style, style_src = parse_citation_style(case, instr)
    genre = "original_article"
    for p, k, v in walk_keys(case):
        if k in ("genre", "article_type", "manuscript_type", "paper_type") and isinstance(v, str):
            genre = v
            break
    else:
        low = instr.lower()
        if "review" in low or "综述" in low:
            genre = "review"
        elif "letter" in low or "通讯" in low:
            genre = "letter"
    if not materials:
        warnings.append("No text materials found; the manuscript cannot be grounded in provided facts.")
    if not images:
        warnings.append("No image files found; figures can only be captioned (do not invent images).")

    ctx = {
        "case_id": str(case_id),
        "language": lang,
        "genre": genre,
        "citation_style": citation_style,
        "citation_style_source": style_src,
        "word_limit": word_limit,
        "abstract_word_limit": abstract_limit,
        "required_sections": req,
        "output_contract_fields": contract_fields,
        "output_contract_raw": contract_raw,
        "instruction": instr[:8000],
        "task_md_path": str(task_md) if task_md.exists() else None,
        "case_json_path": str(case_path) if case_path else None,
        "materials": materials,
        "images": images,
        "inventory": inventory,
        "warnings": warnings,
    }
    write_json(work / "case_context.json", ctx)
    print(json.dumps({
        "case_id": ctx["case_id"], "language": lang, "genre": genre, "citation_style": citation_style,
        "word_limit": word_limit, "abstract_word_limit": abstract_limit,
        "required_sections": req,
        "materials": [m["relpath"] for m in materials], "images": [i["relpath"] for i in images],
        "contract_fields": contract_fields, "warnings": warnings,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
