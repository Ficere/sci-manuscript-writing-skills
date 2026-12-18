#!/usr/bin/env python3
"""Report runtime capabilities relevant to the workflow (no writes, no network)."""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mslib as M


def main():
    input_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "/input")
    info = {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "stdio_only": True,
        "stdlib_modules": {m: importlib.util.find_spec(m) is not None
                           for m in ("json", "zipfile", "difflib", "html", "xml.etree.ElementTree")},
        "pdf_text_route": "stdlib zlib fallback (extract_pdf_text); works for simple FlateDecode text PDFs",
        "docx_route": "stdlib zipfile + word/document.xml -> markdown working chapters",
        "external_tools": {t: shutil.which(t) for t in ("pdftotext", "wkhtmltoimage", "chromium", "google-chrome", "rsvg-convert")},
        "input_dir": str(input_dir),
        "input_exists": input_dir.exists(),
        "input_files": [M.rel(p, input_dir) for p in M.list_input_files(input_dir)] if input_dir.exists() else [],
        "optional_third_party": {m: importlib.util.find_spec(m) is not None
                                 for m in ("fitz", "pypdf", "pdfplumber", "docx", "weasyprint")},
    }
    if info["input_files"]:
        info["case_json_present"] = any(Path(f).name == "case.json" for f in info["input_files"])
        info["task_md_present"] = any(Path(f).name == "task.md" for f in info["input_files"])
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
