#!/usr/bin/env python3
"""Extract research materials into locator-addressable facts, tables, figures and references.

Outputs <work>/materials.json, references.json, facts.json, corpus.txt.
IDs: paragraphs M1.., tables T1.., facts F1.., references R1.., images IMG1..
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys

sys.dont_write_bytecode = True
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    FIGURE_RE, TABLE_RE, extract_numbers, find_files, guess_kind, norm_text, read_json, read_text,
    relpath, sha256_file, write_json,
)

SECTION_WORDS = re.compile(
    r"^(?:\d+(?:\.\d+)*[.)]?\s+)?(?:abstract|introduction|background|methods?|materials and methods|"
    r"methodology|experimental(?: procedures?| setup)?|results?|discussion|conclusions?|limitations?|"
    r"references|bibliography|acknowledg(?:e)?ments?|appendix|supplementary|data availability|"
    r"摘要|引言|方法|材料与方法|实验|结果|讨论|结论|局限|参考文献|致谢|附录)$",
    re.I,
)
ABBREV = ["e.g.", "i.e.", "et al.", "vs.", "Fig.", "fig.", "Eq.", "Ref.", "No.", "Dr.", "Mr.",
          "Ms.", "Prof.", "approx.", "cf.", "etc.", "p.", "pp.", "al."]
ABBR_RE = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(a) for a in ABBREV) + r")\s*")
SENT_SPLIT = re.compile(r"(?<=[。！？])\s*|(?<=[.!?])\s+(?=[A-Z0-9\"“(\u4e00-\u9fff])")


def split_sentences(text):
    protected = ABBR_RE.sub(lambda m: m.group(1).replace(".", "§") + " ", text)
    parts = [p.strip() for p in SENT_SPLIT.split(protected) if p and p.strip()]
    return [p.replace("§", ".") for p in parts] or [text.strip()]


def pdf_simple_text(data: bytes) -> str:
    text = data.decode("latin-1", errors="replace")
    out = []
    for m in re.finditer(r"\((?:\\.|[^\\()])*\)\s*Tj|\[(.*?)\]\s*TJ", text, re.S):
        chunk = m.group(0)
        if "TJ" in chunk and "Tj" not in chunk:
            parts = re.findall(r"\((?:\\.|[^\\()])*\)", chunk)
        else:
            parts = [chunk[: chunk.rfind(")") + 1]]
        for p in parts:
            s = p[1:-1]
            s = re.sub(r"\\([()\\])", r"\1", s).replace("\\n", "\n").replace("\\t", " ")
            if s:
                out.append(s)
    return "\n".join(out)


def extract_pdf(path: Path):
    pages, route = [], None
    try:
        import fitz  # type: ignore
        pages = [{"page": i + 1, "text": pg.get_text("text") or ""} for i, pg in enumerate(fitz.open(str(path)))]
        route = "pymupdf"
    except Exception:
        pass
    if not pages:
        import shutil
        import subprocess
        if shutil.which("pdftotext"):
            try:
                out = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, timeout=120)
                pages = [{"page": i + 1, "text": t} for i, t in enumerate((out.stdout or "").split("\f")) if t.strip()]
                route = "pdftotext"
            except Exception:
                pages = []
    if not pages:
        try:
            from pypdf import PdfReader  # type: ignore
            pages = [{"page": i + 1, "text": (pg.extract_text() or "")} for i, pg in enumerate(PdfReader(str(path)).pages)]
            route = "pypdf"
        except Exception:
            pass
    if not pages:
        try:
            raw = pdf_simple_text(path.read_bytes())
            if raw.strip():
                pages = [{"page": 1, "text": raw}]
                route = "builtin-simple-pdf"
        except Exception:
            pass
    return pages, route


def extract_docx_blocks(path: Path):
    blocks = []
    try:
        from docx import Document  # type: ignore
        doc = Document(str(path))
        for p in doc.paragraphs:
            text = norm_text(p.text)
            if not text:
                continue
            style = ""
            try:
                style = p.style.name or ""
            except Exception:
                pass
            blocks.append({"text": text, "style": style})
        for t in doc.tables:
            rows = [" | ".join(norm_text(c.text) for c in row.cells) for row in t.rows]
            txt = "\n".join(r for r in rows if r.strip())
            if txt.strip():
                blocks.append({"text": txt, "style": "Table"})
        return blocks, "python-docx"
    except Exception:
        pass
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
        for m in re.finditer(r"<w:p[ >].*?</w:p>", xml, re.S):
            frag = m.group(0)
            text = norm_text("".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", frag, re.S)))
            if not text:
                continue
            sm = re.search(r'w:pStyle w:val="([^"]+)"', frag)
            blocks.append({"text": text, "style": sm.group(1) if sm else ""})
        return blocks, "zip-xml"
    except Exception:
        return [], "failed"


def extract_plain_blocks(text: str):
    blocks, buf = [], []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        s = raw.strip()
        if not s:
            if buf:
                blocks.append({"text": " ".join(buf), "style": ""})
                buf = []
            continue
        if re.match(r"^#{1,6}\s+\S", s):
            if buf:
                blocks.append({"text": " ".join(buf), "style": ""})
                buf = []
            blocks.append({"text": s, "style": "Heading"})
            continue
        cand = s.rstrip(" .:：")
        if len(s) < 100 and SECTION_WORDS.match(cand) and not s.endswith((".", "。")):
            if buf:
                blocks.append({"text": " ".join(buf), "style": ""})
                buf = []
            blocks.append({"text": s, "style": "Heading"})
            continue
        buf.append(s)
    if buf:
        blocks.append({"text": " ".join(buf), "style": ""})
    return blocks


def heading_level(block):
    style = (block.get("style") or "").lower()
    text = block.get("text") or ""
    m = re.match(r"^(#{1,6})\s+\S", text)
    if m:
        return len(m.group(1))
    if style.startswith("heading"):
        m = re.search(r"(\d+)", style)
        return int(m.group(1)) if m else 1
    if style == "title":
        return 0
    cand = re.sub(r"^#{1,6}\s+", "", text).strip()
    if len(cand) <= 100 and SECTION_WORDS.match(cand.rstrip(" .:：")) and not cand.endswith((".", "。")):
        return 1
    return None


def clean_heading(text):
    t = re.sub(r"^#{1,6}\s+", "", text).strip()
    t = re.sub(r"^(?:\d+(?:\.\d+)*[.)]?\s+)", "", t).strip()
    return t.rstrip(" .:：")


# ------------------------------------------------------------------ references
def parse_bibtex(text):
    entries = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text):
        typ, key = m.group(1), m.group(2)
        start = m.end()
        depth, i = 1, start
        while i < len(text) and depth > 0:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        body = text[start:i - 1]
        fields = {}
        for fm in re.finditer(r"(\w+)\s*=\s*(?:\{((?:[^{}]|\{[^{}]*\})*)\}|\"([^\"]*)\"|(\d+))", body, re.S):
            val = fm.group(2) if fm.group(2) is not None else (fm.group(3) if fm.group(3) is not None else fm.group(4))
            fields[fm.group(1).lower()] = norm_text((val or "").replace("{", "").replace("}", ""))
        entries.append({"entry_type": typ.lower(), "key": key, **fields,
                        "raw": f"@{typ}{{{key}, ...}}"})
    return entries


def parse_ris(text):
    entries, cur = [], {}
    for line in text.splitlines():
        m = re.match(r"^([A-Z0-9]{2})\s{1,2}-\s*(.*)$", line)
        if not m:
            continue
        tag, val = m.group(1), norm_text(m.group(2))
        if tag == "TY":
            cur = {"type": val}
        elif tag == "ER":
            if cur:
                entries.append(cur)
            cur = {}
        else:
            cur.setdefault(tag, []).append(val)
    if cur:
        entries.append(cur)
    out = []
    for e in entries:
        out.append({
            "key": (e.get("ID") or [""])[0] or None,
            "title": " ".join(e.get("TI", []) + e.get("T1", [])),
            "authors": e.get("AU", []) + e.get("A1", []),
            "year": (e.get("PY") or e.get("Y1") or [None])[0],
            "venue": " ".join(e.get("JO", []) + e.get("JF", []) + e.get("T2", [])),
            "doi": (e.get("DO") or [None])[0],
            "raw": e,
        })
    return out


def parse_reference_line(text):
    """Parse 'Author, A. (2019). Title. Journal. doi:...' or '[1] Author...' style."""
    t = norm_text(text)
    label = None
    m = re.match(r"^\[(\d+)\]\s*(.*)$", t)
    if m:
        label, t = m.group(1), m.group(2)
    doi = None
    dm = re.search(r"10\.\d{4,9}/[^\s,;]+", t)
    if dm:
        doi = dm.group(0).rstrip(".")
    year = None
    ym = re.search(r"\((?:19|20)\d{2}[a-z]?\)|\b(?:19|20)\d{2}\b", t)
    if ym:
        year = re.search(r"(?:19|20)\d{2}", ym.group(0)).group(0)
    authors = None
    am = re.match(r"^([A-Z][^.(]{2,80}?)\s*\((?:19|20)\d{2}", t)
    if am:
        authors = am.group(1).strip()
    title = None
    tm = re.search(r"\((?:19|20)\d{2}[a-z]?\)\.?\s*([^.]+(?:\.[^.]*)?)\.", t)
    if tm:
        title = tm.group(1).strip()
    venue = None
    vm = re.search(r"\((?:19|20)\d{2}[a-z]?\)\..*?\.\s*([^.]+)\.", t)
    if vm:
        venue = vm.group(1).strip()
    return {"label": label, "authors": authors, "year": year, "title": title, "venue": venue,
            "doi": doi, "raw": text}


def is_reference_like(text):
    if len(text) < 35:
        return False
    if re.match(r"^\[\d{1,3}\]\s+\S", text) and re.search(r"(19|20)\d{2}", text):
        return True
    if re.search(r"\b10\.\d{4,9}/", text) and re.search(r"(19|20)\d{2}", text):
        return True
    if re.match(r"^[A-Z][A-Za-z\-']+(?:,\s*[A-Z]\.?)+.*\((?:19|20)\d{2}[a-z]?\)", text):
        return True
    return False


def extract_csv(path: Path, tid_prefix="T"):
    raw = read_text(path)
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    rows = list(csv.reader(io.StringIO(raw), delimiter=delim))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return None
    header = [c.strip() for c in rows[0]]
    body = [[c.strip() for c in r] for r in rows[1:]]
    return {"columns": header, "rows": body, "n_rows": len(body)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    input_dir = Path(args.input)
    work = Path(args.work)
    ctx = read_json(work / "case_context.json")
    if not ctx:
        print("ERROR: run discover.py first", file=sys.stderr)
        return 2
    warnings = []
    sources, paragraphs, tables, facts, references, captions, figures = [], [], [], [], [], [], []
    corpus_parts = []
    para_n = table_n = fact_n = ref_n = img_n = 0

    def add_ref(entry, source_id, locator):
        nonlocal ref_n
        ref_n += 1
        rid = f"R{ref_n}"
        authors = entry.get("authors") or entry.get("author")
        if isinstance(authors, list):
            authors = ", ".join(str(a) for a in authors)
        rec = {"id": rid, "key": entry.get("key"), "authors": authors,
               "year": entry.get("year"), "title": entry.get("title"),
               "venue": entry.get("venue") or entry.get("journal") or entry.get("booktitle")
                        or entry.get("publisher"),
               "doi": entry.get("doi"), "label": entry.get("label"), "entry_type": entry.get("entry_type"),
               "source_id": source_id, "locator": locator}
        raw = entry.get("raw")
        rec["raw"] = raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False)
        references.append(rec)
        return rec

    for si, mat in enumerate(ctx.get("materials", []), start=1):
        sid = f"S{si}"
        path = Path(mat["path"])
        kind = mat["kind"]
        rel = mat["relpath"]
        low = rel.lower()
        route = ""
        prose, table_objs, ref_entries = [], [], []
        n_before = para_n
        if kind == "bib" or path.suffix.lower() == ".bib":
            route = "bibtex"
            ref_entries = parse_bibtex(read_text(path))
        elif path.suffix.lower() == ".ris":
            route = "ris"
            ref_entries = parse_ris(read_text(path))
        elif kind in ("csv", "table"):
            tbl = extract_csv(path)
            route = "csv"
            if tbl:
                table_n += 1
                tid = f"T{table_n}"
                table_objs.append({"id": tid, "source_id": sid, "source_relpath": rel, "name": path.stem,
                                   "columns": tbl["columns"], "rows": tbl["rows"],
                                   "locator": f"{sid} {rel} ({tbl['n_rows']} rows)"})
        elif kind == "pdf":
            pages, route = extract_pdf(path)
            for pg in pages:
                for b in extract_plain_blocks(pg["text"]):
                    b["page"] = pg["page"]
                    prose.append(b)
        elif kind == "docx":
            blocks, route = extract_docx_blocks(path)
            prose = blocks
        elif kind == "html":
            raw = read_text(path)
            raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
            raw = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h[1-6]>", "\n", raw)
            raw = re.sub(r"<[^>]+>", " ", raw)
            prose, route = extract_plain_blocks(raw), "html"
        elif kind == "json":
            obj = read_json(path)
            route = "json"
            # structured reference list?
            if isinstance(obj, dict) and isinstance(obj.get("references"), list):
                ref_entries = [r for r in obj["references"] if isinstance(r, dict)]
                obj = {k: v for k, v in obj.items() if k != "references"}
            if isinstance(obj, list) and obj and all(isinstance(r, dict) and ("doi" in r or "title" in r) for r in obj[:5]):
                ref_entries = obj
            else:
                def walk(x, prefix=""):
                    if isinstance(x, dict):
                        for k, v in x.items():
                            walk(v, f"{prefix}.{k}" if prefix else str(k))
                    elif isinstance(x, list):
                        for i, v in enumerate(x):
                            walk(v, f"{prefix}[{i}]")
                    elif x not in (None, ""):
                        s = norm_text(str(x))
                        if s:
                            prose.append({"text": f"{prefix}: {s}" if prefix else s, "style": "", "page": None})
                if not ref_entries:
                    walk(obj)
        else:
            prose, route = extract_plain_blocks(read_text(path)), "plain"

        # prose blocks -> paragraphs (detect headings, refs)
        current_section = "(material)"
        p_in_section = 0
        n_paras = 0
        for b in prose:
            text = norm_text(b["text"])
            if not text:
                continue
            if heading_level(b) is not None:
                current_section = clean_heading(text)
                p_in_section = 0
                continue
            if is_reference_like(text):
                ref_entries.append(parse_reference_line(text))
                continue
            para_n += 1
            p_in_section += 1
            n_paras += 1
            page = b.get("page")
            locator = f"{sid} {rel} §{current_section} ¶{p_in_section}" + (f" (p.{page})" if page else "")
            rec = {"id": f"M{para_n}", "source_id": sid, "source_relpath": rel, "section": current_section,
                   "text": text, "page": page, "locator": locator,
                   "sentences": split_sentences(text), "word_count": len(re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", text))}
            paragraphs.append(rec)
            corpus_parts.append(text + "\n")
            for m in extract_numbers(text):
                if len(facts) >= 1500:
                    break
                fact_n += 1
                facts.append({"id": f"F{fact_n}", "raw": m["raw"], "norm": m["norm"],
                              "structural": m["structural"], "context": m["context"],
                              "paragraph": rec["id"], "section": current_section, "source_id": sid,
                              "source_relpath": rel, "page": page, "locator": locator})
            m = FIGURE_RE.match(text)
            if m and len(text) <= 800:
                captions.append({"id": f"C{len(captions) + 1}", "kind": "figure", "label": f"Fig. {m.group(1)}",
                                 "text": text, "paragraph": rec["id"], "source_id": sid, "locator": locator})
            else:
                m = TABLE_RE.match(text)
                if m and len(text) <= 800:
                    captions.append({"id": f"C{len(captions) + 1}", "kind": "table", "label": f"Table {m.group(1)}",
                                     "text": text, "paragraph": rec["id"], "source_id": sid, "locator": locator})
        for t in table_objs:
            tables.append(t)
            corpus_parts.append(" | ".join(t["columns"]) + "\n")
            for row in t["rows"]:
                line = " | ".join(row)
                corpus_parts.append(line + "\n")
                for ci, cell in enumerate(row):
                    for m in extract_numbers(cell):
                        if len(facts) >= 1500:
                            break
                        fact_n += 1
                        col = t["columns"][ci] if ci < len(t["columns"]) else f"col{ci + 1}"
                        facts.append({"id": f"F{fact_n}", "raw": m["raw"], "norm": m["norm"],
                                      "structural": m["structural"],
                                      "context": f"{t['name']}: {col}={cell}",
                                      "paragraph": None, "table": t["id"], "section": t["name"],
                                      "source_id": sid, "source_relpath": rel, "page": None,
                                      "locator": f"{t['locator']} [{col}]"})
        # references
        for r in ref_entries:
            rec = add_ref(r, sid, f"{sid} {rel}")
            corpus_parts.append((rec.get("raw") or "") + "\n")
        if ref_entries and ("ref" in low or "bib" not in low):
            pass
        sources.append({"id": sid, "relpath": rel, "kind": kind, "route": route, "paragraphs": n_paras,
                        "tables": len(table_objs), "references": len(ref_entries),
                        "chars": sum(len(p["text"]) for p in paragraphs if p["source_id"] == sid)})

    # images
    for img in ctx.get("images", []):
        img_n += 1
        p = Path(img["path"])
        stem = p.stem.lower()
        label = None
        mm = re.search(r"(fig(?:ure)?|tab(?:le)?)[\s_-]*(\d+[a-z]?)", stem)
        if mm:
            label = (f"Fig. {mm.group(2).upper()}" if mm.group(1).startswith("fig") else f"Table {mm.group(2)}")
        figures.append({"id": f"IMG{img_n}", "path": str(p), "relpath": img["relpath"], "label": label,
                        "caption_candidates": [c for c in captions if c["label"] == label]})
    # map captions to figures
    for cap in captions:
        if cap["kind"] != "figure":
            continue
        for f in figures:
            if f.get("label") == cap["label"] and not f.get("caption"):
                f["caption"] = cap["text"]
                f["caption_locator"] = cap["locator"]

    corpus = norm_text("".join(corpus_parts))
    (work / "corpus.txt").write_text(corpus, encoding="utf-8")
    by_id = {r["id"]: r for r in references}
    by_key = {}
    for r in references:
        if r.get("key"):
            by_key[r["key"]] = r["id"]
        if r.get("label"):
            by_key[str(r["label"])] = r["id"]
    write_json(work / "references.json", {"references": references, "by_id": by_id, "by_key": by_key})
    write_json(work / "facts.json", {"facts": facts})
    write_json(work / "materials.json", {
        "sources": sources, "paragraphs": paragraphs, "tables": tables, "captions": captions,
        "figures": figures, "warnings": warnings,
    })
    stats = {"sources": len(sources), "paragraphs": len(paragraphs), "tables": len(tables),
             "facts": len(facts), "references": len(references), "figures": len(figures),
             "captions": len(captions), "chars": len(corpus)}
    print(json.dumps({"stats": stats,
                      "references": [(r["id"], r.get("key"), r.get("year"), (r.get("title") or "")[:50]) for r in references[:12]],
                      "tables": [(t["id"], t["name"], len(t["rows"])) for t in tables],
                      "figures": [(f["id"], f["relpath"], f.get("label")) for f in figures],
                      "warnings": warnings}, ensure_ascii=False, indent=2))
    if not paragraphs and not tables and not references:
        print("ERROR: no material content extracted.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
