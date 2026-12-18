#!/usr/bin/env python3
"""Shared helpers for the tracked-manuscript-editing skill (Python 3 stdlib only).

No network, no third-party imports. All paths are explicit so the same module can
run inside the evaluation sandbox (/skills/weekly-skill/scripts) and locally.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
import zlib
from html import unescape
from pathlib import Path

TEXT_EXT = {".md", ".markdown", ".txt", ".rst", ".tex", ".html", ".htm",
            ".xml", ".json", ".jsonl", ".csv", ".tsv", ".yaml", ".yml", ".bib"}
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}

ANN_BEGIN = "<!-- EDITORIAL-ANNOTATION:BEGIN id={cid} target={target} -->"
ANN_END = "<!-- EDITORIAL-ANNOTATION:END id={cid} -->"
ANN_BLOCK_RE = re.compile(
    r"<!-- EDITORIAL-ANNOTATION:BEGIN id=(?P<cid>[^\s]+) target=(?P<target>[^\s]+) -->\n"
    r".*?<!-- EDITORIAL-ANNOTATION:END id=(?P=cid) -->\n?",
    re.S)


# ----------------------------------------------------------------------------- io
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_text(t: str) -> str:
    return sha256_bytes(t.encode("utf-8", "replace"))


def read_text(p) -> str:
    b = Path(p).read_bytes()
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("utf-8", "replace")


def write_text(p, t: str) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t, encoding="utf-8")


def read_json(p, default=None):
    p = Path(p)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(p, obj) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def find_quote(haystack: str, quote: str):
    """Return (start, end) when quote is an exact or whitespace-normalised substring."""
    if not haystack or not quote:
        return None
    idx = haystack.find(quote)
    if idx >= 0:
        return (idx, idx + len(quote))
    h, q = norm_ws(haystack), norm_ws(quote)
    if not q:
        return None
    j = h.find(q)
    if j >= 0:
        return (j, j + len(q))
    return None


def numbers_in(s: str):
    return set(re.findall(r"(?<![A-Za-z_])[-+]?\d+(?:\.\d+)?", s or ""))


def strip_annotations(text: str):
    """Remove inserted editorial-annotation blocks; return (clean_text, [block dict])."""
    blocks = []
    for m in ANN_BLOCK_RE.finditer(text):
        blocks.append({"change_id": m.group("cid"), "target_id": m.group("target"),
                       "span": [m.start(), m.end()]})
    clean = ANN_BLOCK_RE.sub("", text)
    return clean, blocks


# ------------------------------------------------------------------------- extract
def html_to_text(s: str) -> str:
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)</(p|div|h[1-6]|li|tr|section|article|blockquote|table|figcaption)>", "\n\n", s)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = unescape(s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n\n", s)
    return s.strip()


def _pdf_unescape(s: str) -> str:
    s = re.sub(r"\\([nrtbf()\\])", lambda m: {"n": "\n", "r": "\r", "t": "\t", "b": "", "f": "",
                                               "(": "(", ")": ")", "\\": "\\"}.get(m.group(1), m.group(1)), s)
    s = re.sub(r"\\([0-7]{1,3})", lambda m: chr(int(m.group(1), 8)), s)
    return s


def extract_pdf_text(path):
    """Small stdlib fallback: inflate FlateDecode streams and pull Tj/TJ literals."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None
    chunks = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        data = m.group(1)
        try:
            data = zlib.decompress(data)
        except Exception:
            pass
        text = data.decode("latin-1", "ignore")
        for tm in re.finditer(r"\((?:\\.|[^\\()])*\)\s*Tj|\[(.*?)\]\s*TJ", text, re.S):
            frag = tm.group(0)
            if tm.group(1) is not None:
                parts = re.findall(r"\((?:\\.|[^\\()])*\)", tm.group(1))
                chunks.append("".join(_pdf_unescape(p[1:-1]) for p in parts))
            else:
                lit = re.match(r"\((.*)\)\s*Tj", frag, re.S)
                if lit:
                    chunks.append(_pdf_unescape(lit.group(1)))
            chunks.append("\n")
    out = "".join(chunks)
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip() if len(out.strip()) >= 40 else None


def extract_docx_text(path):
    """Read word/document.xml with stdlib zipfile; headings -> markdown, tables -> pipes."""
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
    except Exception:
        return None
    try:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(xml)
    except Exception:
        return None
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    out = []

    def para_text(p):
        return "".join(t.text or "" for t in p.iter(ns + "t")).strip()

    body = root.find(ns + "body")
    if body is None:
        return None
    for el in list(body):
        if el.tag == ns + "p":
            style = ""
            pPr = el.find(ns + "pPr")
            if pPr is not None:
                ps = pPr.find(ns + "pStyle")
                if ps is not None:
                    style = ps.get(ns + "val", "")
            txt = para_text(el)
            if not txt:
                continue
            m = re.match(r"Heading\s*(\d)", style or "", re.I) or re.match(r"heading\s*(\d)", style or "")
            if m:
                out.append("#" * int(m.group(1)) + " " + txt)
            elif style.lower() == "title":
                out.append("# " + txt)
            else:
                out.append(txt)
        elif el.tag == ns + "tbl":
            rows = []
            for tr in el.findall(ns + "tr"):
                cells = [para_text(tc).replace("|", "\\|") for tc in tr.findall(ns + "tc")]
                rows.append("| " + " | ".join(cells) + " |")
            if rows:
                out.append("\n".join(rows))
    return "\n\n".join(out).strip()


def extract_text_from_file(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        return extract_pdf_text(path)
    if ext == ".docx":
        return extract_docx_text(path)
    if ext in (".html", ".htm"):
        return html_to_text(read_text(path))
    if ext == ".json":
        try:
            obj = json.loads(read_text(path))
        except Exception:
            return read_text(path)
        return flatten_json_text(obj)
    if ext in (".md", ".txt", ".rst", ".tex", ".xml", ".jsonl", ".csv", ".tsv", ".bib"):
        return read_text(path)
    return None


def flatten_json_text(obj, out=None):
    out = [] if out is None else out
    if isinstance(obj, str):
        if len(obj.strip()) >= 12:
            out.append(obj.strip())
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                flatten_json_text(v, out)
            elif isinstance(v, str):
                flatten_json_text(v, out)
    elif isinstance(obj, list):
        for v in obj:
            flatten_json_text(v, out)
    return "\n\n".join(out)


# --------------------------------------------------------------- source ingestion
def _text_to_paragraphs(text: str):
    """Split extracted source text into paragraph blocks, keeping headings as text."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = [p.strip() for p in re.split(r"\n\s*\n", text)]
    blocks = []
    for p in parts:
        if not p:
            continue
        # split very long paragraphs (PDF extraction often lacks blank lines)
        if len(p) > 2500 and "\n" in p:
            lines = [ln.strip() for ln in p.split("\n") if ln.strip()]
            cur = []
            for ln in lines:
                cur.append(ln)
                if sum(len(x) for x in cur) > 700:
                    blocks.append(" ".join(cur))
                    cur = []
            if cur:
                blocks.append(" ".join(cur))
        else:
            blocks.append(re.sub(r"\s*\n\s*", " ", p))
    return blocks


def source_blocks_from_text(text: str, relpath: str, start_index: int = 1):
    blocks = []
    for i, p in enumerate(_text_to_paragraphs(text)):
        blocks.append({
            "source_id": f"S{start_index + i:04d}",
            "locator": f"SRC:{relpath}#S{start_index + i:04d}",
            "file": relpath,
            "text": p,
            "sha256": sha256_text(p),
        })
    return blocks


# ------------------------------------------------------------- manuscript parsing
MARKER_COMMENT = re.compile(r"^<!--\s*(?:id\s*[:=]\s*|target\s*[:=]\s*|block\s*[:=]\s*)?([A-Za-z][A-Za-z0-9_.:-]{2,40})\s*-->$")
MARKER_INLINE = re.compile(r"^(\[\s*([A-Za-z][A-Za-z0-9_.:-]{2,40})\s*\]|\{\#([A-Za-z][A-Za-z0-9_.:-]{2,40})\})\s+(.*)$")


def split_text_blocks(text: str, relpath: str):
    """Split a markdown/plain-text chapter into ordered, offset-addressed blocks.

    Blocks: heading / paragraph / table / formula / code.  Inline `[ID]` or `{#ID}`
    markers and preceding HTML comment marker lines are attached as `target_markers`
    without moving offsets."""
    lines = text.splitlines(keepends=True)
    offsets, pos = [], 0
    for ln in lines:
        offsets.append(pos)
        pos += len(ln)
    blocks = []
    i, n = 0, len(lines)
    pending = []
    ch = Path(relpath).stem
    while i < n:
        line_raw = lines[i]
        s = line_raw.strip()
        if not s:
            i += 1
            continue
        m = MARKER_COMMENT.match(s)
        if m:
            pending.append(m.group(1))
            i += 1
            continue
        marker_inline = None
        mi = MARKER_INLINE.match(s)
        if mi:
            marker_inline = mi.group(2) or mi.group(3)
        start = offsets[i]
        if re.match(r"^#{1,6}\s", s):
            kind = "heading"
            end = start + len(line_raw)
            j = i + 1
        elif s.startswith("```"):
            kind = "code"
            j = i + 1
            while j < n and not lines[j].strip().startswith("```"):
                j += 1
            j = min(j + 1, n)
            end = offsets[j] if j < n else len(text)
        elif s.startswith("$$"):
            kind = "formula"
            j = i + 1
            if not (s.endswith("$$") and len(s) > 2):
                while j < n and not lines[j].strip().endswith("$$"):
                    j += 1
            j = min(j + 1, n)
            end = offsets[j] if j < n else len(text)
        elif s.startswith("|"):
            kind = "table"
            j = i + 1
            while j < n and lines[j].strip().startswith("|"):
                j += 1
            end = offsets[j] if j < n else len(text)
        else:
            kind = "paragraph"
            j = i + 1
            while j < n:
                nxt = lines[j].strip()
                if not nxt or nxt.startswith("#") and re.match(r"^#{1,6}\s", nxt):
                    break
                if nxt.startswith("|") or nxt.startswith("```") or nxt.startswith("$$"):
                    break
                if MARKER_COMMENT.match(nxt):
                    break
                j += 1
            end = offsets[j] if j < n else len(text)
        body = text[start:end].rstrip("\n")
        markers = list(pending)
        pending = []
        if marker_inline:
            markers.append(marker_inline)
        blocks.append({
            "block_id": f"{ch}-B{len(blocks) + 1:04d}",
            "file": relpath,
            "start": start,
            "end": end,
            "kind": kind,
            "text": body,
            "sha256": sha256_text(body),
            "target_markers": markers,
        })
        i = j
    return blocks


JSON_TEXT_KEYS = ("text", "content", "paragraph", "body", "sentence", "value")
JSON_ID_KEYS = ("id", "block_id", "paragraph_id", "target_id", "label", "para_id", "uid")


def split_json_blocks(obj, relpath: str):
    """Find paragraph-like objects in a JSON manuscript; return blocks with json paths."""
    blocks = []

    def walk(node, path):
        if isinstance(node, dict):
            has_text = next((k for k in JSON_TEXT_KEYS if isinstance(node.get(k), str)), None)
            id_val = next((node[k] for k in JSON_ID_KEYS if isinstance(node.get(k), (str, int))), None)
            if has_text and len(node[has_text].strip()) >= 1:
                markers = [str(id_val)] if id_val is not None else []
                blocks.append({
                    "block_id": f"{Path(relpath).stem}-J{len(blocks) + 1:04d}",
                    "file": relpath,
                    "json_path": path,
                    "kind": "heading" if re.match(r"^#{1,6}\s", node[has_text].strip()) else "paragraph",
                    "text": node[has_text],
                    "text_key": has_text,
                    "sha256": sha256_text(node[has_text]),
                    "target_markers": markers,
                })
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    walk(v, path + [k])
        elif isinstance(node, list):
            for idx, v in enumerate(node):
                walk(v, path + [idx])

    walk(obj, [])
    return blocks


def get_json_path(obj, path):
    cur = obj
    for p in path:
        cur = cur[p]
    return cur


def json_set_path(obj, path, value):
    cur = obj
    for p in path[:-1]:
        cur = cur[p]
    cur[path[-1]] = value


def json_preserved(orig, revised, added_paths=None):
    """Recursively compare; allow only newly added keys/items recorded in added_paths."""
    problems = []

    def cmp(a, b, path):
        if type(a) is not type(b):
            problems.append(f"{path}: type changed {type(a).__name__}->{type(b).__name__}")
            return
        if isinstance(a, dict):
            for k in a:
                if k not in b:
                    problems.append(f"{path}.{k}: key removed")
                else:
                    cmp(a[k], b[k], f"{path}.{k}")
            for k in b:
                if k not in a and (added_paths is None or not any(
                        f"{path}.{k}".endswith(p) or f"{path}.{k}" == p for p in added_paths)):
                    problems.append(f"{path}.{k}: unexpected new key")
        elif isinstance(a, list):
            if len(b) < len(a):
                problems.append(f"{path}: list shrank {len(a)}->{len(b)}")
                return
            for idx in range(len(a)):
                cmp(a[idx], b[idx], f"{path}[{idx}]")
            for idx in range(len(a), len(b)):
                if added_paths is None or not any(
                        f"{path}[{idx}]".endswith(p) or f"{path}[{idx}]" == p for p in added_paths):
                    problems.append(f"{path}[{idx}]: unexpected new item")
        else:
            if a != b:
                problems.append(f"{path}: value changed")

    cmp(orig, revised, "$")
    return problems


# ------------------------------------------------------------------ discovery/input
def list_input_files(input_dir):
    out = []
    root = Path(input_dir)
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        out.append(p)
    return out


def rel(path, base):
    try:
        return str(Path(path).resolve().relative_to(Path(base).resolve()))
    except ValueError:
        return str(path)


def is_text_file(p) -> bool:
    return Path(p).suffix.lower() in TEXT_EXT


def strip_marker(text: str, marker: str) -> str:
    t = text
    m = re.match(r"^\[\s*" + re.escape(marker) + r"\s*\]\s+", t)
    if m:
        return t[m.end():]
    m = re.match(r"^\{\#" + re.escape(marker) + r"\}\s+", t)
    if m:
        return t[m.end():]
    return t


def die(msg: str, code: int = 2):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)
