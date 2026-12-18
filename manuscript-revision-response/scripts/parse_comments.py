#!/usr/bin/env python3
"""parse_comments.py — turn reviewer-comments.md into structured items and
atomic sub-requirements (heuristic draft, meant to be reviewed by the agent).

Outputs <work>/comments.json:
  reviewers[]  — reviewer/editor groups
  items[]      — one per numbered/bulleted comment, with original quote, type,
                 severity and sub_requirements[] (C1.1, C1.2, ...)
  flattened[]  — flat list of sub-requirements for coverage checks
  counts       — totals

Usage:
  python3 parse_comments.py --input /input --work /app/work [--files a,b]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textlib as tl  # noqa: E402

HEADER_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(Reviewer|Referee|审稿人|Reviewer\s*#?)\s*#?\s*(\d+|[一二三四五六七八九十])\s*[:：.\-]?\s*(.*)$",
    re.IGNORECASE)
EDITOR_RE = re.compile(r"^\s*(?:#{1,6}\s*)?(Editor|编辑|Handling Editor|Associate Editor)\s*[:：.\-]?\s*(.*)$",
                       re.IGNORECASE)
ITEM_RE = re.compile(
    r"^\s*(?:(?:(\d{1,2})\s*[\.\)、:：])|(?:[-*•]\s+)|(?:Comment|COMMENT|意见|评论)\s*#?\s*(\d+)\s*[:：.\-]?\s*|"
    r"(?:R|Q)\s*(\d+)\s*[\.\):\-]\s*)\s*(.*)$")

ENUM_RE = re.compile(r"(?:^|\s)(?:\(?\d{1,2}\)|\(?[a-dA-D]\)|第[一二三四五六七八九十][，,、])\s*")
ACK_RE = re.compile(r"^(we (thank|appreciate|are grateful)|thank you|thanks|this (is|presents) (a )?(well|nice|good|interesting)|"
                    r"the (manuscript|paper|study) is (well|nicely|clearly)|nice work|good (paper|work)|感谢|谢谢|我们感谢|"
                    r"本文|这篇论文(写得很|结构清晰|很有意义))", re.IGNORECASE)

EXPERIMENT_CUES = re.compile(
    r"\b(new|additional|further|more|extra)\s+(experiment|experiments|assay|assays|validation|data)\b|"
    r"\b(perform|conduct|carry out|do|run)\b[^.]{0,40}\b(experiment|experiments|assay|assays|validation|"
    r"western blot|qpcr|rt-qpcr|elisa|flow cytometry|immunostaining|immunohistochem\w*|knockout|knockdown|"
    r"rescue experiment|in vivo|in vitro|animal experiment|replicate|replicates)\b|"
    r"\b(repeat|replicate|reproduce)\b[^.]{0,30}\b(experiment|experiments|study|measurement|measurements)\b|"
    r"\b(experimental validation|wet[- ]lab|bench experiment)\b|"
    r"补做实验|补充实验|额外实验|重复实验|增加实验|新实验|补充验证|动物实验|湿实验|补充[^。]{0,6}实验",
    re.IGNORECASE)
ANALYSIS_CUES = re.compile(
    r"\b(re-?analy[sz]e|re-?analysis|re-?run|recomput\w*|redo (the )?analysis|additional analysis|new analysis|"
    r"sensitivity analysis|subgroup analysis|power (analysis|calculation)|sample size calculation|"
    r"statistical test|significance test|regression analysis|bootstrapping)\b|"
    r"重做分析|重新分析|补充分析|重做统计|敏感性分析|亚组分析|功效分析|样本量计算|统计检验|统计分析",
    re.IGNORECASE)
CITATION_CUES = re.compile(
    r"\b(cite|citation|citations|reference|references|literature|prior work|previous studies|related work|"
    r"relevant papers?|credit)\b|引用|文献|参考文献|先前研究|相关研究", re.IGNORECASE)
DATA_CUES = re.compile(
    r"\b(provide|add|include|share|deposit|release|report|show)\b[^.]{0,50}\b(data|dataset|raw data|code|"
    r"sample sizes?|numbers|values|measurements|patient characteristics|demographics)\b|"
    r"补充数据|提供数据|原始数据|数据共享|数据可用性|公开数据|代码", re.IGNORECASE)
CLARIFY_CUES = re.compile(
    r"\b(clarify|explain|describe|specify|define|detail|elaborate|make clear|unclear|ambiguous|state|distinguish|"
    r"justify|rationale|how (was|were|did|do)|why|what (was|is|are))\b|说明|解释|明确|澄清|描述|定义|不清楚|有歧义|为何|为什么|如何|交代",
    re.IGNORECASE)
CORRECT_CUES = re.compile(
    r"\b(correct|fix|error|mistake|inconsistent|inconsistency|wrong|incorrect|contradict\w*|mismatch|"
    r"typo|mislabel\w*|typo)\b|更正|错误|不一致|矛盾|错别字|笔误|有误", re.IGNORECASE)
REWRITE_CUES = re.compile(
    r"\b(rewrite|rephrase|revise|shorten|expand|improve|language|grammar|awkward|overclaim\w*|overstat\w*|"
    r"tone|wording|phrase|edit|polish|concise|redundant|verbose|jargon)\b|改写|修改|润色|语言|语法|表达|措辞|过度|"
    r"语气|精简|扩展|重写|冗余|术语",
    re.IGNORECASE)
FORMAT_CUES = re.compile(
    r"\b(format|formatting|figure|figures|table|tables|legend|line number|reference style|supplementary|layout|"
    r"font|abbreviation|units?|caption)\b|格式|图表|图注|行号|排版|补充材料|缩写|单位|字体",
    re.IGNORECASE)
ETHICS_CUES = re.compile(
    r"\b(ethic|ethics|ethical approval|irb|institutional review|consent|conflict of interest|competing interest|"
    r"funding|data availability statement|registration|trial registration)\b|伦理|知情同意|利益冲突|基金|数据可用性声明|注册",
    re.IGNORECASE)
MAJOR_CUES = re.compile(
    r"\b(major|fundamental|critical|essential|must|strongly|seriously|significant concern|central|key concern|"
    r"fatal|major concern)\b|主要问题|核心问题|严重|必须|关键|根本|致命|不可接受", re.IGNORECASE)
MINOR_CUES = re.compile(r"\b(minor|suggestion|suggest|optional|nice to have|typo|grammar)\b|小问题|建议|可选|错别字|润色",
                        re.IGNORECASE)
ACTION_VERBS = re.compile(
    r"\b(add|clarify|explain|provide|show|report|include|revise|rewrite|move|cite|compare|discuss|expand|"
    r"shorten|correct|define|justify|perform|conduct|repeat|replicate|test|quantify|analy[sz]e|state|specify|"
    r"remove|describe|detail|elaborate|check|proofread|fix|distinguish|confirm|discuss|extend|benefit)\b|补充|说明|解释|提供|展示|报告|纳入|修改|改写|调整|引用|"
    r"比较|讨论|扩展|缩短|更正|定义|论证|做|重复|检验|量化|分析|明确|删除|统一|描述|核对|修正",
    re.IGNORECASE)


def classify_segment(seg):
    seg_l = seg.strip()
    verbs = sorted({m.group(0).lower() for m in ACTION_VERBS.finditer(seg_l)})
    evidence = None
    if EXPERIMENT_CUES.search(seg_l):
        evidence = "experiment"
    elif ANALYSIS_CUES.search(seg_l):
        evidence = "analysis"
    elif CITATION_CUES.search(seg_l):
        evidence = "citation"

    if ACK_RE.search(seg_l) and not verbs:
        kind = "acknowledgement"
    elif evidence == "experiment":
        kind = "add_experiment"
    elif evidence == "citation" and re.search(r"add|cite|include|discuss|补充|引用|增加", seg_l, re.IGNORECASE):
        kind = "add_citation"
    elif DATA_CUES.search(seg_l):
        kind = "add_data"
    elif evidence == "analysis":
        kind = "add_analysis"
    elif CORRECT_CUES.search(seg_l):
        kind = "correct"
    elif CLARIFY_CUES.search(seg_l):
        kind = "clarify"
    elif REWRITE_CUES.search(seg_l):
        kind = "rewrite"
    elif FORMAT_CUES.search(seg_l):
        kind = "format"
    elif verbs:
        kind = "other"
    else:
        kind = "statement"
    if kind == "add_data" and evidence is None:
        evidence = "data"

    confidence = "high" if (verbs or evidence) and len(seg_l) > 15 else "medium"
    if kind in ("statement", "acknowledgement"):
        confidence = "medium" if len(seg_l) <= 12 else "high"
    return {
        "text": seg_l,
        "kind": kind,
        "action_verbs": verbs,
        "evidence_type": evidence,
        "requires_experiment": evidence == "experiment",
        "evidence_needed": evidence is not None,
        "confidence": confidence,
    }


def split_subrequirements(text, cid):
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return []
    # split at sentence-ending punctuation (keep Chinese/English)
    parts = []
    last = 0
    for m in re.finditer(r"(?<=[.!?。！？])\s+|(?<=[;；])\s*", text):
        seg = text[last:m.end()].strip()
        if seg:
            parts.append(seg)
        last = m.end()
    if last < len(text) and text[last:].strip():
        parts.append(text[last:].strip())
    # further split enumerations "(1) ... (2) ..." or "1) ... 2) ..."
    expanded = []
    for seg in parts:
        marks = list(ENUM_RE.finditer(seg))
        if len(marks) >= 2:
            starts = [m.start() for m in marks]
            # only split when the first marker is near the start or after a lead-in
            pieces = []
            for k, s in enumerate(starts):
                e = starts[k + 1] if k + 1 < len(starts) else len(seg)
                piece = seg[s:e].strip(" ;；")
                piece = re.sub(r"^(?:\(?\d{1,2}\)|\(?[a-dA-D]\)|第[一二三四五六七八九十][，,、])\s*", "", piece).strip()
                piece = re.sub(r"(?:\s|\(|\))(?:(?:\(?\d{1,2}\)|\(?[a-dA-D]\)))\s+", " ", piece).strip()
                piece = re.sub(r"\s+(?:and|or|并|和)\s*$", "", piece, flags=re.IGNORECASE).strip()
                if piece:
                    pieces.append(piece)
            if pieces:
                expanded.extend(pieces)
                continue
        expanded.append(seg)
    subs = []
    for seg in expanded:
        seg = seg.strip(" -–—;；")
        if len(seg) < 4:
            continue
        info = classify_segment(seg)
        if info["kind"] in ("acknowledgement",) and len(subs) > 0:
            # keep acknowledgements only if they are the whole comment; otherwise fold into previous context
            continue
        subs.append(info)
    if not subs and text:
        subs.append(classify_segment(text))
    for k, s in enumerate(subs, 1):
        s["id"] = f"{cid}.{k}"
    return subs


def comment_type(subs, text):
    kinds = [s["kind"] for s in subs]
    ev = [s["evidence_type"] for s in subs if s.get("evidence_type")]
    low = text.lower()
    if ETHICS_CUES.search(text):
        return "ethics"
    if "add_experiment" in kinds:
        return "methodology"
    if "add_analysis" in kinds or "analysis" in ev:
        return "statistics"
    if "add_data" in kinds:
        return "data"
    if "add_citation" in kinds or "citation" in ev:
        return "citation"
    if "clarify" in kinds:
        return "clarity"
    if "correct" in kinds:
        return "accuracy"
    if "rewrite" in kinds:
        return "writing"
    if "format" in kinds:
        return "format"
    if "data" in low:
        return "data"
    return "other"


def comment_severity(subs, text):
    if any(s.get("requires_experiment") for s in subs):
        return "major"
    if MAJOR_CUES.search(text):
        return "major"
    if MINOR_CUES.search(text):
        return "minor"
    if any(s["kind"] in ("add_analysis", "add_data", "correct", "add_citation") for s in subs):
        return "major"
    return "minor"


def parse_comments_text(text, source="reviewer-comments.md"):
    lines = text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    reviewers = []
    items = []
    cur_reviewer = "Reviewer"
    cur_item = None
    cur_text_parts = []

    def flush():
        nonlocal cur_item, cur_text_parts
        if cur_item is not None:
            cur_item["quote"] = re.sub(r"\s+", " ", " ".join(cur_text_parts)).strip()
            subs = split_subrequirements(cur_item["quote"], cur_item["id"])
            cur_item["sub_requirements"] = subs
            cur_item["type"] = comment_type(subs, cur_item["quote"])
            cur_item["severity"] = comment_severity(subs, cur_item["quote"])
            cur_item["summary"] = (tl.normalize_ws(cur_item["quote"])[:180])
            items.append(cur_item)
        cur_item = None
        cur_text_parts = []

    def add_reviewer(label):
        nonlocal cur_reviewer
        cur_reviewer = label
        if label not in reviewers:
            reviewers.append(label)

    idx = 0
    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        # headers
        mh = HEADER_RE.match(line)
        if mh and len(stripped) < 90 and not re.search(r"[.?!。？！]\s*$", stripped):
            flush()
            add_reviewer(f"Reviewer {mh.group(2)}")
            tail = mh.group(3).strip(" :：-")
            if tail:
                idx += 1
                cid = f"C{idx}"
                cur_item = {"id": cid, "reviewer": cur_reviewer}
                cur_text_parts = [tail]
            continue
        me = EDITOR_RE.match(line)
        if me and len(stripped) < 90 and not re.search(r"[.?!。？！]\s*$", stripped):
            flush()
            add_reviewer("Editor")
            tail = me.group(2).strip(" :：-")
            if tail:
                idx += 1
                cid = f"C{idx}"
                cur_item = {"id": cid, "reviewer": cur_reviewer}
                cur_text_parts = [tail]
            continue
        if re.match(r"^\s*#{1,6}\s+(response|rebuttal|reply|回复|回应)", stripped, re.IGNORECASE):
            flush()
            continue
        if re.match(r"^\s*#{1,6}\s+", stripped):
            # other markdown headings (document titles, section banners) are not comments
            flush()
            continue
        mi = ITEM_RE.match(line)
        indent = len(line) - len(line.lstrip(" \t"))
        if mi and indent <= 1:
            flush()
            idx += 1
            cid = f"C{idx}"
            cur_item = {"id": cid, "reviewer": cur_reviewer}
            tail = (mi.group(4) or "").strip()
            cur_text_parts = [tail] if tail else []
        else:
            if cur_item is None:
                # un-numbered prose: start an item
                idx += 1
                cur_item = {"id": f"C{idx}", "reviewer": cur_reviewer}
                cur_text_parts = []
            cur_text_parts.append(stripped)
    flush()
    # fallback: no markers at all -> split by blank paragraphs
    if not items:
        paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        for k, p in enumerate(paras, 1):
            subs = split_subrequirements(p, f"C{k}")
            items.append({"id": f"C{k}", "reviewer": cur_reviewer, "quote": re.sub(r"\s+", " ", p),
                          "sub_requirements": subs, "type": comment_type(subs, p),
                          "severity": comment_severity(subs, p), "summary": p[:180]})
    flat = []
    for it in items:
        for s in it["sub_requirements"]:
            flat.append(dict(s, comment_id=it["id"], reviewer=it["reviewer"],
                             comment_type=it["type"], comment_severity=it["severity"]))
    return {
        "source": source,
        "reviewers": reviewers,
        "items": items,
        "flattened": flat,
        "counts": {
            "reviewers": len(reviewers), "items": len(items), "sub_requirements": len(flat),
            "major": sum(1 for i in items if i["severity"] == "major"),
            "minor": sum(1 for i in items if i["severity"] == "minor"),
            "needs_experiment": sum(1 for i in items if any(s.get("requires_experiment") for s in i["sub_requirements"])),
            "needs_evidence": sum(1 for s in flat if s.get("evidence_needed")),
        },
        "method_note": "Heuristic parse: verify each item/sub-requirement against the original comment file before responding.",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--files", default=None, help="comma-separated reviewer comment files (relative to input)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    inp = Path(args.input)
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    inv_path = work / "case_inventory.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8")) if inv_path.exists() else {}
    files = [f.strip() for f in args.files.split(",")] if args.files else (inv.get("comments_paths") or [])
    if not files:
        print("ERROR: no reviewer comment files found (use --files)")
        return 2
    texts = []
    used = []
    for rel in files:
        p = Path(rel)
        if not p.exists():
            p = inp / rel
        t = tl.read_text(p)
        if t:
            texts.append(t)
            used.append(str(rel))
    if not texts:
        print("ERROR: reviewer comment files are empty/unreadable:", files)
        return 2
    combined = "\n\n".join(texts)
    parsed = parse_comments_text(combined, source=",".join(used))
    parsed["source_files"] = used
    out = Path(args.out) if args.out else work / "comments.json"
    out.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    (work / "comments_flat.md").write_text(
        "# Comments flat list (heuristic)\n\n" + "\n".join(
            f"- **{s['id']}** [{s['comment_id']} · {s['reviewer']} · {s['comment_type']} · {s['comment_severity']}] "
            f"({s['kind']} / evidence={s['evidence_type']}) {s['text']}"
            for s in parsed["flattened"]) + "\n", encoding="utf-8")
    print("reviewers:", parsed["reviewers"])
    print("counts:", json.dumps(parsed["counts"], ensure_ascii=False))
    for it in parsed["items"]:
        print(f"- {it['id']} [{it['reviewer']} · {it['type']} · {it['severity']}] "
              f"subreqs={len(it['sub_requirements'])}: {it['summary'][:100]}")
    print("->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
