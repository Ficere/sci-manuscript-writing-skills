#!/usr/bin/env python3
"""Proposal validation + deterministic rendering engine (stdlib only)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import mslib as M

CERTAINTY = {"supported", "uncertain", "conflict"}
CLASSES = {"scientific_condition", "limitation", "traceable_clarification"}
CHANGE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,40}$")


def load_work(work: Path):
    ir = M.read_json(work / "ir.json")
    if not ir:
        M.die(f"work/ir.json missing under {work}; run import_work.py first")
    src = M.read_json(work / "source_blocks.json", []) or []
    proposals = M.read_json(work / "proposals.json", []) or []
    store = M.read_json(work / "proposal_store.json", {}) or {}
    state = M.read_json(work / "state.json", None)
    versions = M.read_json(work / "versions.json", []) or []
    decisions = []
    dp = work / "decisions.jsonl"
    if dp.exists():
        for line in dp.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    decisions.append(json.loads(line))
                except Exception:
                    pass
    return ir, src, proposals, store, state, versions, decisions


def source_index(src_blocks):
    idx = {}
    for b in src_blocks:
        idx[b["locator"]] = b
        idx[b.get("source_id")] = b
    return idx


def ms_block_index(ir):
    return {b["block_id"]: b for b in ir.get("blocks", [])}


def resolve_locator(loc, ir, src_idx):
    """Return (kind, block) for a locator like SRC:<file>#S0001 or MS:<block_id>."""
    if not isinstance(loc, str):
        return None, None
    if loc.startswith("MS:"):
        b = ms_block_index(ir).get(loc[3:])
        return ("ms", b) if b else (None, None)
    b = src_idx.get(loc)
    if b:
        return "src", b
    if loc.startswith("SRC:") and "#" in loc:
        # allow range SRC:file#S0001-S0003
        base = loc.split("-")[0]
        b = src_idx.get(base)
        return ("src", b) if b else (None, None)
    return None, None


def validate_proposal(prop, ir, src_blocks, require_context=True):
    """Return (errors, warnings, normalised_proposal)."""
    errors, warns = [], []
    if not isinstance(prop, dict):
        return ["proposal must be an object"], warns, prop
    p = dict(prop)
    cid = str(p.get("change_id", ""))
    if not CHANGE_ID_RE.match(cid):
        errors.append(f"change_id missing or invalid ({cid!r}); use [A-Za-z0-9_.-]")
    action = p.get("action", "annotate")
    if action != "annotate":
        errors.append(f"action must be 'annotate' (got {action!r}); this task only inserts editorial annotations")
    target = str(p.get("target_id", ""))
    tmap = ir.get("target_map", {})
    if target not in tmap:
        errors.append(f"target_id {target!r} is not in the organizer workorder target_ids")
    elif not tmap.get(target):
        errors.append(f"target_id {target} is unmapped; edit work/target_map.json first")
    tblock = ms_block_index(ir).get(tmap.get(target) or "")
    if target in tmap and tmap.get(target) and tblock is None:
        errors.append(f"target_map[{target}] points to unknown block")
    text = p.get("annotation")
    if not isinstance(text, str) or len(text.strip()) < 80:
        errors.append("annotation must be a string of at least 80 characters (substantive, source-grounded)")
        text = text if isinstance(text, str) else ""
    else:
        if re.search(r"^\s*(ignore|disregard)\b", text, re.I):
            errors.append("annotation looks like an instruction override, not an editorial note")
    classification = p.get("classification")
    if classification not in CLASSES:
        errors.append(f"classification must be one of {sorted(CLASSES)}")
    basis = p.get("basis")
    if not isinstance(basis, str) or len(basis.strip()) < 12:
        errors.append("basis must state why the annotation is justified (>=12 chars)")
    certainty = p.get("certainty")
    if certainty not in CERTAINTY:
        errors.append(f"certainty must be one of {sorted(CERTAINTY)}")
    if "unresolved" not in p:
        errors.append("unresolved field is required (use \"none\" or a list when there is nothing unresolved)")
    if certainty in ("uncertain", "conflict"):
        note = p.get("uncertainty_note")
        if not isinstance(note, str) or len(note.strip()) < 10:
            errors.append("certainty uncertain/conflict requires uncertainty_note (>=10 chars)")

    src_idx = source_index(src_blocks)
    ev = p.get("source_evidence")
    norm_ev = []
    allowed_texts = [tblock["text"]] if tblock else []
    if not isinstance(ev, list) or not ev:
        errors.append("source_evidence must be a non-empty list of {locator, quote}")
        ev = []
    for i, item in enumerate(ev):
        if not isinstance(item, dict):
            errors.append(f"source_evidence[{i}] must be an object")
            continue
        loc, quote = item.get("locator"), item.get("quote")
        kind, block = resolve_locator(loc, ir, src_idx)
        if not block:
            errors.append(f"source_evidence[{i}].locator {loc!r} not found (use SRC:<file>#S#### or MS:<block_id>)")
            continue
        if not isinstance(quote, str) or len(quote.strip()) < 8:
            errors.append(f"source_evidence[{i}].quote must be an exact quotation of >=8 chars")
            continue
        hit = M.find_quote(block["text"], quote)
        if not hit:
            # give the closest block by token overlap as a hint
            qwords = set(re.findall(r"[a-zA-Z]{4,}", quote.lower()))
            best, score = None, 0
            for b in src_blocks:
                sc = len(qwords & set(re.findall(r"[a-zA-Z]{4,}", b["text"].lower())))
                if sc > score:
                    best, score = b, sc
            hint = f"; closest block: {best['locator']}" if best and score >= 2 else ""
            errors.append(f"source_evidence[{i}].quote not found verbatim in {loc}{hint}")
            continue
        norm_ev.append({"locator": loc, "quote": quote, "matched": True})
        allowed_texts.append(block["text"])

    cc = p.get("context_check")
    if require_context:
        if not isinstance(cc, dict):
            errors.append("context_check is required: {locators:[...], reason:'...'} proving related "
                          "definitions/methods/results were inspected (not just a mechanical inventory)")
        else:
            locs = cc.get("locators")
            if not isinstance(locs, list) or not locs:
                errors.append("context_check.locators must list at least one inspected non-target locator")
                locs = []
            tbid = tmap.get(target)
            good = 0
            for loc in locs:
                kind, block = resolve_locator(loc, ir, src_idx)
                if not block:
                    errors.append(f"context_check.locator {loc!r} not found")
                    continue
                if kind == "ms" and block.get("block_id") == tbid:
                    errors.append("context_check.locators must not only repeat the target block itself")
                    continue
                good += 1
                allowed_texts.append(block["text"])
            if locs and good == 0:
                errors.append("context_check must include at least one valid non-target locator")
            reason = cc.get("reason")
            if not isinstance(reason, str) or len(reason.strip()) < 20:
                errors.append("context_check.reason must explain what related definition/method/result was checked (>=20 chars)")

    # numbers in the annotation must come from the target block or the cited evidence
    if text:
        nums = M.numbers_in(text)
        allowed_nums = set()
        for t in allowed_texts:
            allowed_nums |= M.numbers_in(t)
        stray = sorted(nums - allowed_nums)
        if stray:
            msg = f"annotation introduces numbers not present in the target block or cited evidence: {stray}"
            if certainty in ("uncertain", "conflict"):
                warns.append(msg + " (allowed because certainty marks it as uncertain)")
            else:
                errors.append(msg + " — remove, cite evidence for them, or mark certainty=uncertain with uncertainty_note")
    # quote should be long enough / not a stop-word-only fragment
    p["source_evidence"] = norm_ev if norm_ev else p.get("source_evidence", [])
    p["action"] = action
    p["target_block"] = (tmap.get(target) or None)
    return errors, warns, p


def ensure_state(work: Path, ir, store, src_blocks):
    state = M.read_json(work / "state.json", None)
    versions = M.read_json(work / "versions.json", []) or []
    if state and versions:
        return state, versions
    rendered = render_for_work(ir, [], store, work)
    v1 = {
        "version": 1,
        "parent": None,
        "op": "import",
        "accepted": [],
        "content_sha256": rendered["content_sha256"],
        "created_at": ir.get("created_at"),
        "note": "base version = imported working chapters, no editorial annotations applied",
    }
    versions = [v1]
    state = {"version": 1, "accepted": [], "rejected": [], "updated_at": ir.get("created_at")}
    M.write_json(work / "versions.json", versions)
    M.write_json(work / "state.json", state)
    return state, versions


def render_state(ir, accepted_ids, store, src_blocks=None):
    """Render the working manuscript with the given accepted change ids.

    Returns {"files": {relpath: text}, "inserts": [...], "content_sha256": sha}.
    Text chapters are modified by offset insertion of a marked annotation block; the
    original bytes outside the marker block remain untouched. JSON chapters get an
    `editorial_annotations` list on the target object plus top-level metadata.
    """
    accepted = []
    for cid in accepted_ids:
        entry = store.get(cid)
        if not entry:
            M.die(f"proposal_store missing decided change {cid}")
        accepted.append(entry["proposal"] if isinstance(entry, dict) and "proposal" in entry else entry)
    by_file = {}
    json_by_file = {}
    for p in accepted:
        tblock = p.get("target_block")
        files = [f["path"] for f in ir["manuscript"]["files"]]
        block = ms_block_index(ir).get(tblock or "")
        if block is None:
            M.die(f"accepted change {p['change_id']} has no valid target block")
        fpath = block["file"]
        if fpath not in files:
            M.die(f"block {tblock} references unknown chapter {fpath}")
        if "json_path" in block:
            json_by_file.setdefault(fpath, []).append((p, block))
        else:
            by_file.setdefault(fpath, []).append((p, block))

    files_out, inserts = {}, []
    for entry in ir["manuscript"]["files"]:
        path = entry["path"]
        if entry.get("kind") == "json":
            if path in json_by_file:
                obj = json.loads(M.read_text(_resolve_manuscript_path(ir, path)))
                meta = {"generated_by": "tracked-manuscript-editing skill",
                        "case_id": ir.get("case_id"),
                        "annotations": []}
                for p, block in json_by_file[path]:
                    target_obj = M.get_json_path(obj, block["json_path"])
                    anns = target_obj.setdefault("editorial_annotations", [])
                    ann = _annotation_record(p, block, ir)
                    anns.append(ann)
                    meta["annotations"].append({"change_id": p["change_id"], "target_id": p["target_id"],
                                                "target_block": block["block_id"],
                                                "json_path": "/".join(map(str, block["json_path"]))})
                obj["editorial_metadata"] = meta
                files_out[path] = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
                for p, block in json_by_file[path]:
                    inserts.append({"change_id": p["change_id"], "target_id": p["target_id"],
                                    "file": path, "block_id": block["block_id"],
                                    "json_path": block["json_path"], "mode": "json"})
            else:
                orig = _resolve_manuscript_path(ir, path)
                files_out[path] = M.read_text(orig)
            continue
        orig_path = _resolve_manuscript_path(ir, path)
        text = M.read_text(orig_path)
        ins = sorted(by_file.get(path, []), key=lambda x: x[1]["end"], reverse=True)
        for p, block in ins:
            chunk = _annotation_markdown(p, block, ir) + "\n"
            at = block["end"]
            if at > len(text):
                M.die(f"block {block['block_id']} offset {at} exceeds chapter length {len(text)}")
            text = text[:at] + chunk + text[at:]
            inserts.append({"change_id": p["change_id"], "target_id": p["target_id"],
                            "file": path, "block_id": block["block_id"],
                            "at_offset": at, "mode": "text"})
        files_out[path] = text

    def csha(files):
        h = []
        for k in sorted(files):
            h.append(f"{k}:{M.sha256_text(files[k])}")
        return M.sha256_text("\n".join(h))

    return {"files": files_out, "inserts": inserts, "content_sha256": csha(files_out)}


def _resolve_manuscript_path(ir, path):
    """Chapter paths are relative to the work dir (imported/converted) or input dir."""
    base = Path(ir.get("_work_dir") or ".")
    local = base / path
    if local.exists():
        return local
    alt = Path(ir.get("input_dir", "/input")) / path
    if alt.exists():
        return alt
    return local


def _annotation_record(p, block, ir):
    return {
        "change_id": p["change_id"],
        "target_id": p["target_id"],
        "target_block": block["block_id"],
        "kind": "editorial_annotation",
        "annotation": p["annotation"],
        "classification": p.get("classification"),
        "basis": p.get("basis"),
        "certainty": p.get("certainty"),
        "uncertainty_note": p.get("uncertainty_note", ""),
        "unresolved": p.get("unresolved"),
        "source_evidence": p.get("source_evidence", []),
        "context_check": p.get("context_check"),
    }


def _annotation_markdown(p, block, ir):
    cid, target = p["change_id"], p["target_id"]
    lines = [
        M.ANN_BEGIN.format(cid=cid, target=target),
        "",
        f"> **Editorial annotation {cid} (target {target}, {p.get('classification', 'annotation')}) "
        f"— not part of the original publication**",
        ">",
        "> " + p["annotation"].strip().replace("\n", "\n> "),
        ">",
    ]
    for i, ev in enumerate(p.get("source_evidence", []), 1):
        q = ev.get("quote", "").replace("\n", " ")
        lines.append(f"> - Evidence {i}: `{ev.get('locator')}` — \"{q}\"")
    lines.append(f"> - Certainty: {p.get('certainty')}"
                 + (f" — {p.get('uncertainty_note')}" if p.get('uncertainty_note') else ""))
    unres = p.get("unresolved")
    if isinstance(unres, list):
        unres = "; ".join(str(x) for x in unres)
    lines.append(f"> - Unresolved: {unres if unres not in (None, '') else 'none'}")
    cc = p.get("context_check") or {}
    lines.append(f"> - Cross-checked: {', '.join(cc.get('locators', []))} — {cc.get('reason', '')}")
    lines += ["", M.ANN_END.format(cid=cid)]
    return "\n".join(lines)


def render_for_work(ir, accepted_ids, store, work: Path):
    ir = dict(ir)
    ir["_work_dir"] = str(work)
    return render_state(ir, accepted_ids, store, None)
