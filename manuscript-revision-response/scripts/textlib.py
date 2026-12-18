#!/usr/bin/env python3
"""textlib.py — shared manuscript indexing + locating helpers.

Manuscript blocks keep raw character offsets into the original text so edits can
be applied to spans and the result diffed without reflowing unrelated content.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

SECTION_KEYS = [
    ("abstract", ["abstract", "摘要", "summary"]),
    ("introduction", ["introduction", "background", "引言", "前言", "背景"]),
    ("methods", ["methods", "materials and methods", "method", "methodology", "experimental procedures",
                 "patients and methods", "方法", "材料与方法", "实验方法"]),
    ("results", ["results", "findings", "结果"]),
    ("discussion", ["discussion", "讨论"]),
    ("conclusions", ["conclusion", "conclusions", "结论"]),
    ("limitations", ["limitations", "limitation", "strengths and limitations", "局限"]),
    ("references", ["references", "bibliography", "reference list", "参考文献"]),
    ("data_availability", ["data availability", "data and code availability", "availability of data",
                           "数据可用性", "数据可用"]),
    ("ethics", ["ethics", "ethics statement", "ethical approval", "consent", "institutional review",
                "伦理", "知情同意"]),
    ("funding", ["funding", "funding statement", "资助", "基金"]),
    ("conflicts", ["conflict of interest", "conflicts of interest", "competing interests", "declaration of interests",
                   "利益冲突"]),
    ("acknowledgements", ["acknowledgements", "acknowledgments", "致谢"]),
    ("supplementary", ["supplementary", "supplementary material", "supporting information", "补充材料"]),
]

HEADING_NAMES = set()
for _canon, _names in SECTION_KEYS:
    HEADING_NAMES.update(_names)
common_heading_re = re.compile(
    r"^(?:abstract|introduction|background|methods?|materials and methods|methodology|results?|discussion|"
    r"conclusions?|limitations|references|bibliography|data availability|ethics(?: statement)?|funding|"
    r"conflicts? of interest|competing interests|acknowledge?ments?|supplementary(?: material)?|"
    r"摘要|引言|前言|背景|方法|材料与方法|结果|讨论|结论|局限|参考文献|数据可用性|伦理|基金|利益冲突|致谢|补充材料)$",
    re.IGNORECASE,
)


def read_text(path, limit=8_000_000):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except Exception:
        return None


def sha256_file(path, n=None):
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except Exception:
        return ""
    d = h.hexdigest()
    return d if n is None else d[:n]


def sha256_text(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()


def normalize_ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


def canonical_section(title, text=""):
    low = (title or "").strip().strip("*#: ").lower()
    for canon, names in SECTION_KEYS:
        for n in names:
            if low == n or low.startswith(n + " ") or low.startswith(n + ":") or low.startswith(n + "（"):
                return canon
    for canon, names in SECTION_KEYS:
        for n in names:
            if len(n) >= 5 and n in low:
                return canon
    return "other"


def _heading_info(line, in_markdown=True):
    """Return (is_heading, level, title) for a single line."""
    s = line.strip()
    if not s or len(s) > 160:
        return False, 0, ""
    m = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", s)
    if m:
        return True, len(m.group(1)), m.group(2).strip()
    m = re.match(r"^\*\*([^*]{2,90})\*\*:?\s*$", s)
    if m:
        return True, 2, m.group(1).strip()
    if common_heading_re.match(s.rstrip(":：").strip()):
        return True, 1, s.rstrip(":：").strip()
    m = re.match(r"^(?:\d{1,2})[\.\)]\s+([A-Z][A-Za-z /&-]{2,48})$", s)
    if m and m.group(1).strip().lower().rstrip("s") in {n.rstrip("s") for n in HEADING_NAMES}:
        return True, 2, m.group(1).strip()
    return False, 0, ""


def parse_manuscript(text, source_name="manuscript"):
    """Parse text into heading/paragraph blocks with raw offsets + sentence ids."""
    text = text or ""
    lines = []
    pos = 0
    for line in text.splitlines(keepends=True):
        start = pos
        content = line.rstrip("\r\n")
        lines.append((start, start + len(content), content, line))
        pos += len(line)

    blocks = []
    section = "other"
    section_heading = ""
    section_start = 0
    pid_counter = 0
    sections = []
    i = 0
    n_lines = len(lines)
    while i < n_lines:
        start, end, content, raw = lines[i]
        is_h, level, title = _heading_info(content)
        # setext heading: next line is === or ---
        if not is_h and content.strip() and i + 1 < n_lines:
            nxt = lines[i + 1][2].strip()
            if re.fullmatch(r"={3,}|-{3,}", nxt) and len(content.strip()) <= 120:
                is_h, level, title = True, 1, content.strip()
        if is_h:
            if sections and sections[-1]["heading"] is not None:
                sections[-1]["end"] = start
            canonical = canonical_section(title)
            if canonical == "other" and section not in ("other", "") and level >= 2:
                canonical = section  # subsection inherits the parent section (e.g. Statistical analysis -> methods)
            section = canonical
            section_heading = title
            b = {"kind": "heading", "id": f"H{len([b for b in blocks if b['kind'] == 'heading']) + 1:03d}",
                 "level": level, "title": title, "section": canonical, "text": content,
                 "start": start, "end": end, "line_start": i + 1, "line_end": i + 1, "sentences": []}
            blocks.append(b)
            sections.append({"section": canonical, "heading": title, "heading_block": b["id"],
                             "start": start, "end": len(text), "line_start": i + 1,
                             "paragraphs": []})
            i += 1
            if i < n_lines and re.fullmatch(r"={3,}|-{3,}", lines[i][2].strip()):
                i += 1
            continue
        if not content.strip():
            i += 1
            continue
        # paragraph: consume until blank line / heading / setext underline / table break
        p_start = start
        p_end = end
        p_lines = [content]
        j = i + 1
        while j < n_lines:
            s2, e2, c2, r2 = lines[j]
            if not c2.strip():
                break
            h2, _, _ = _heading_info(c2)
            if h2:
                break
            if j + 1 < n_lines and re.fullmatch(r"={3,}|-{3,}", lines[j + 1][2].strip()) and len(c2.strip()) <= 120:
                break
            p_lines.append(c2)
            p_end = e2
            j += 1
        ptext = text[p_start:p_end]
        pid_counter += 1
        pid = f"P{pid_counter:03d}"
        sentences = split_sentences(ptext, pid, p_start)
        b = {"kind": "paragraph", "id": pid, "pid": pid, "section": section,
             "section_heading": section_heading, "text": ptext,
             "start": p_start, "end": p_end, "line_start": i + 1, "line_end": j,
             "is_table": ptext.lstrip().startswith("|"), "sentences": sentences}
        blocks.append(b)
        if sections:
            sections[-1]["paragraphs"].append(pid)
        else:
            sections.append({"section": section, "heading": None, "heading_block": None,
                             "start": p_start, "end": len(text), "line_start": 1, "paragraphs": [pid]})
        i = j
    if sections:
        sections[-1]["end"] = len(text)
    for sec in sections:
        sec["line_end"] = text.count("\n", 0, min(max(sec.get("end", 0), 0), len(text))) + 1
    # de-duplicate section entries by (start) keeping order
    paras = [b for b in blocks if b["kind"] == "paragraph"]
    return {
        "source": source_name,
        "sha256": sha256_text(text),
        "text_length": len(text),
        "blocks": blocks,
        "sections": sections,
        "paragraph_ids": [p["pid"] for p in paras],
        "paragraphs": {p["pid"]: {k: v for k, v in p.items() if k != "sentences"} for p in paras},
        "headings": [b for b in blocks if b["kind"] == "heading"],
        "counts": {
            "blocks": len(blocks), "paragraphs": len(paras),
            "headings": len([b for b in blocks if b["kind"] == "heading"]),
            "words": len(re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", text)),
            "sentences": sum(len(p["sentences"]) for p in paras),
        },
    }


def split_sentences(paragraph, pid, base_offset):
    """Sentence spans within a paragraph (offsets are absolute in the manuscript)."""
    out = []
    if not paragraph.strip():
        return out
    # split on sentence-final punctuation followed by space/newline or CJK boundary
    pieces = []
    last = 0
    for m in re.finditer(r"[.!?。！？](?:[\"'”’)\]]+)?(?=\s+|$)", paragraph):
        end = m.end()
        seg = paragraph[last:end]
        if seg.strip():
            pieces.append((last, end))
        last = end
    if last < len(paragraph) and paragraph[last:].strip():
        pieces.append((last, len(paragraph)))
    if not pieces:
        pieces = [(0, len(paragraph))]
    for k, (a, b) in enumerate(pieces, 1):
        seg = paragraph[a:b]
        # trim leading whitespace but keep absolute offsets
        lead = len(seg) - len(seg.lstrip())
        trail = len(seg) - len(seg.rstrip())
        out.append({"id": f"{pid}-S{k}", "text": seg.strip(),
                    "start": base_offset + a + lead, "end": base_offset + b - trail})
    return out


def locate_in_index(index, needle, max_hits=10):
    """Find a (whitespace-normalised) needle inside paragraph texts of an index.

    Returns list of {paragraph_id, section, line_start, line_end, quote, match_start}
    (offset into the paragraph's raw text when exact).
    """
    if not needle or not str(needle).strip():
        return []
    q = normalize_ws(needle)
    hits = []
    for pid, p in index.get("paragraphs", {}).items():
        hay = p.get("text") or ""
        hay_n = normalize_ws(hay)
        if q in hay_n:
            idx = hay_n.index(q)
            # approximate raw match start: first ~ token
            first_tok = q.split(" ")[0]
            raw_idx = hay.find(first_tok)
            hits.append({"paragraph_id": pid, "section": p.get("section"),
                         "line_start": p.get("line_start"), "line_end": p.get("line_end"),
                         "quote": q[:240], "match_start": raw_idx if raw_idx >= 0 else None,
                         "occurrence": sum(1 for h in hits if h["paragraph_id"] == pid) + 1})
            if len(hits) >= max_hits:
                break
    return hits


# ---------------------------------------------------------------------------
# Facts: numbers / units / citations / key terms
# ---------------------------------------------------------------------------
NUM_RE = re.compile(r"(?<![A-Za-z0-9_])(-?\d+(?:,\d{3})*(?:\.\d+)?(?:\s*[×x]\s*10\s*\^?\s*-?\d+)?)\s*"
                    r"(%|‰|mg|kg|µg|μg|ng|g|mL|ml|µL|μL|L|mM|µM|μM|nM|pM|mM|min|h|hr|hrs|d|day|days|wk|weeks?|"
                    r"mo|months?|yr|years?|°C|K|mV|V|mA|A|Hz|kHz|MHz|nm|µm|μm|mm|cm|m|km|Da|kDa|bp|kb|"
                    r"cells?|patients?|samples?|donors?|mice|rats?|replicates?|n)?(?![A-Za-z0-9_])")
CITE_NUM_RE = re.compile(r"\[(\d+(?:\s*[,–\-]\s*\d+)*)\]")
CITE_AUTH_RE = re.compile(r"\(([A-Z][A-Za-z'\-]+(?:\s+(?:et al\.?|and\s+[A-Z][A-Za-z'\-]+))?,?\s*(?:19|20)\d{2}[a-z]?)\)")
STAT_RE = re.compile(r"\b(p\s*[<=>]\s*0?\.\d+|n\s*=\s*\d+|95%\s*CI|confidence interval|SD|SE|SEM|IQR|mean\s*±|"
                     r"significant(?:ly)?|no significance|NS)\b", re.IGNORECASE)


def extract_facts(text):
    nums = []
    for m in NUM_RE.finditer(text or ""):
        token = m.group(0).strip()
        if len(token) < 2:
            continue
        if m.group(1) in ("0", "1") and not m.group(2):
            continue
        start = max(0, m.start() - 50)
        end = min(len(text), m.end() + 50)
        nums.append({"value": m.group(1), "unit": (m.group(2) or "").strip(), "token": token,
                     "context": normalize_ws(text[start:end])})
    cites = []
    for m in CITE_NUM_RE.finditer(text or ""):
        cites.append({"style": "numeric", "raw": m.group(0), "keys": [x.strip() for x in re.split(r"[,]", m.group(1))]})
    for m in CITE_AUTH_RE.finditer(text or ""):
        cites.append({"style": "author-year", "raw": m.group(0), "keys": [m.group(1)]})
    stats = [m.group(0) for m in STAT_RE.finditer(text or "")]
    # numeric key set for preservation checks: group by value+unit
    return {"numbers": nums, "citations": cites, "stats_tokens": stats}


def fact_keys(facts):
    """Canonical preservation keys for numeric tokens (value+unit), deduped."""
    keys = []
    seen = set()
    for n in facts.get("numbers", []):
        v = str(n["value"]).replace(" ", "")
        u = (n.get("unit") or "").strip().lower()
        k = v + ("|" + u if u else "")
        if k in seen:
            continue
        seen.add(k)
        keys.append({"key": k, "value": n["value"], "unit": n.get("unit") or "",
                     "example_context": n.get("context", "")})
    return keys


def load_docx(path):
    try:
        import docx  # type: ignore
    except Exception:
        return None, "python-docx not installed"
    try:
        d = docx.Document(str(path))
        parts = []
        for para in d.paragraphs:
            t = para.text.strip()
            if not t:
                continue
            style = (para.style.name or "").lower() if para.style is not None else ""
            if "heading" in style:
                parts.append("## " + t)
            else:
                parts.append(t)
        for table in d.tables:
            rows = []
            for row in table.rows:
                rows.append("| " + " | ".join(c.text.strip().replace("\n", " ") for c in row.cells) + " |")
            if rows:
                parts.append("\n".join(rows))
        return "\n\n".join(parts), None
    except Exception as exc:
        return None, f"docx parse failed: {exc}"


def load_pdf(path):
    try:
        import fitz  # type: ignore
        doc = fitz.open(str(path))
        return "\n\n".join(page.get_text() for page in doc), None
    except Exception:
        pass
    import shutil
    import subprocess
    if shutil.which("pdftotext"):
        try:
            out = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, timeout=120)
            if out.returncode == 0 and out.stdout.strip():
                return out.stdout, None
            return None, f"pdftotext failed: {out.stderr[:200]}"
        except Exception as exc:
            return None, f"pdftotext failed: {exc}"
    return None, "no PDF text extractor available"


def load_manuscript_file(path):
    """Read any supported manuscript file into text. Returns (text, format, err)."""
    p = Path(path)
    ext = p.suffix.lower()
    if ext in (".md", ".markdown", ".txt", ".rst", ".tex"):
        return read_text(p), ext.lstrip("."), None
    if ext == ".docx":
        return load_docx(p)
    if ext == ".pdf":
        return load_pdf(p)
    return read_text(p), ext.lstrip("."), None
