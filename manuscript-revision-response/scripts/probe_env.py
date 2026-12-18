#!/usr/bin/env python3
"""probe_env.py — 5-second environment probe (manuscript revision skill)."""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    info = {"python": sys.version.split()[0], "platform": platform.platform(),
            "executable": sys.executable, "modules": {}, "converters": {}}
    for mod in ("docx", "fitz", "pdfplumber", "PIL", "numpy", "pandas"):
        try:
            m = __import__(mod)
            info["modules"][mod] = getattr(m, "__version__", "present")
        except Exception:
            info["modules"][mod] = None
    for tool in ("pdftotext", "pandoc", "python3"):
        info["converters"][tool] = shutil.which(tool)
    info["notes"] = []
    if not info["modules"].get("docx"):
        info["notes"].append("python-docx missing: .docx input cannot be converted (ask for markdown/text or use pandoc).")
    if not info["modules"].get("fitz") and not info["converters"].get("pdftotext"):
        info["notes"].append("No PDF text extractor: PDF input would need OCR/runtime tools.")
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    out = work / "env_report.json"
    out.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print("python:", info["python"], "| modules:", {k: bool(v) for k, v in info["modules"].items()})
    for n in info["notes"]:
        print("NOTE:", n)
    print("env report:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
