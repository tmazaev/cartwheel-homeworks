"""HW5: build and evaluate an LLM judge for `invented_process_or_exception`.

Run from the repository root, for example:

    uv run python -m analysis.run_judges export-labels
    uv run python -m analysis.run_judges prepare
    uv run python -m analysis.run_judges split
    uv run python -m analysis.run_judges dev analysis/prompts/invented_process_or_exception-v0.txt
    uv run python -m analysis.run_judges test invented_process_or_exception-vN

Label convention in HW5 files: 1 = Pass (failure absent), 0 = Fail.
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODE = "invented_process_or_exception"
# The handout uses gpt-4o-mini. No OpenAI key was available (2026-12-01), so
# the student chose claude-sonnet-4-6 via the Anthropic key, still run through
# the Cartwheel DocETL helper. The same model is used for dev and test.
JUDGE_MODEL = "claude-sonnet-4-6"

TRACE_EXPORT = ROOT / "traces" / "support_traces.json"
HW4_LABELS = ROOT / "analysis" / "state" / "labels" / f"{MODE}.jsonl"
SUGGESTIONS = ROOT / "analysis" / "state" / "hw5_label_suggestions.json"
HW5_LABELS = ROOT / "analysis" / "state" / "hw5_labels" / f"{MODE}.jsonl"
INPUTS = ROOT / "analysis" / "state" / "hw5_trace_inputs.json"
REPORT_DIR = ROOT / "analysis" / "report"


# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------


def export_labels() -> list[dict]:
    """Write the HW5 label file (1 = Pass) from HW4 labels plus new labels.

    HW4 labels use 1 = failure present, so they are inverted. The HW4 file
    itself is left untouched. New labels come from the reviewed suggestions
    (accepted by the student on 2026-12-01).

    Run once. Later label fixes are appended to the file (old record marked
    superseded_by), so rerunning this would erase them.
    """
    if HW5_LABELS.exists():
        raise SystemExit(f"{HW5_LABELS} exists; label fixes are appended there, not re-exported")
    rows: list[dict] = []
    for line in HW4_LABELS.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        rows.append({
            "trace_id": r["trace_id"],
            "label": 1 - int(r["label"]),
            "session_id": r.get("session_id"),
            "evidence": r.get("evidence", ""),
            "origin": "hw4 label, inverted to Pass=1",
        })
    for s in json.loads(SUGGESTIONS.read_text()):
        rows.append({
            "trace_id": s["trace_id"],
            "label": int(s["suggested_label"]),
            "session_id": s["session_id"],
            "evidence": s["evidence"],
            "origin": "hw5 agent suggestion, accepted by student 2026-12-01",
        })
    ids = [r["trace_id"] for r in rows]
    assert len(ids) == len(set(ids)), "duplicate trace ids in labels"
    HW5_LABELS.parent.mkdir(parents=True, exist_ok=True)
    HW5_LABELS.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return rows


def _hw5_labels() -> dict[str, dict]:
    """Live label per trace: skip superseded records, last record wins."""
    live = {}
    for line in HW5_LABELS.read_text().splitlines():
        if line.strip() and not (r := json.loads(line)).get("superseded_by"):
            live[r["trace_id"]] = r
    return live


# ---------------------------------------------------------------------------
# Part B: judge inputs
# ---------------------------------------------------------------------------


def _judge_message(m: dict) -> dict:
    """Keep role and text/tool data; make the tool name visible in the text.

    The helpers flatten a tool_call to its arguments only, so the tool name is
    carried inside the arguments object.
    """
    role = m.get("role")
    if role == "tool_call":
        return {"role": "tool_call", "name": m.get("name"),
                "arguments": {"tool": m.get("name"), "arguments": m.get("arguments")}}
    if role == "tool_result":
        return {"role": "tool_result", "name": m.get("name"), "content": m.get("content"),
                "text": f"{m.get('name')} returned {json.dumps(m.get('content'))}"}
    return {"role": role, "text": m.get("text", "")}


def _eligible(labels: dict[str, dict], session_of: dict[str, str]) -> list[str]:
    """One labeled trace per conversation.

    When a conversation has several labeled turns, keep a Fail turn if there
    is one (Fails are the scarce class), else the latest turn.
    """
    by_session: dict[str, list[str]] = defaultdict(list)
    for tid in labels:
        by_session[session_of[tid]].append(tid)
    keep = []
    for tids in by_session.values():
        fails = [t for t in tids if labels[t]["label"] == 0]
        keep.append((fails or tids)[-1])
    return sorted(keep)


def prepare_inputs() -> list[dict]:
    """Save one judge input per eligible labeled conversation.

    Each record has the original trace id and the messages of that turn,
    preceded by the earlier turns of the same conversation. Labels, review
    notes and scenario metadata are left out so nothing leaks to the judge.
    """
    from analysis.helpers.normalization import normalize_trace

    labels = _hw5_labels()
    raw = json.loads(TRACE_EXPORT.read_text())["traces"]
    traces = [normalize_trace(r) for r in raw]
    session_of = {t["trace_id"]: t["meta"]["session_id"] for t in traces}
    by_session: dict[str, list[dict]] = defaultdict(list)
    for t in traces:
        by_session[t["meta"]["session_id"]].append(t)
    for turns in by_session.values():
        turns.sort(key=lambda t: t["timestamp"] or "")

    records = []
    for tid in _eligible(labels, session_of):
        turns = by_session[session_of[tid]]
        idx = next(i for i, t in enumerate(turns) if t["trace_id"] == tid)
        messages = [_judge_message(m) for t in turns[: idx + 1] for m in t["trace"]]
        records.append({"trace_id": tid, "trace": messages})
    INPUTS.write_text(json.dumps(records, indent=1))
    return records


# ---------------------------------------------------------------------------
# Part B: split
# ---------------------------------------------------------------------------


def split_data(mode: str = MODE) -> dict[str, list[str]]:
    from analysis.helpers import split_labels

    records = json.loads(INPUTS.read_text())
    return split_labels(
        mode,
        fractions=(0.20, 0.40, 0.40),
        seed=7,
        min_per_class=10,
        eligible_trace_ids=[record["trace_id"] for record in records],
    )


def split_counts(mode: str = MODE) -> dict[str, dict[str, int]]:
    splits = json.loads((ROOT / "analysis" / "state" / "splits.json").read_text())[mode]
    labels = _hw5_labels()
    return {
        name: {"pass": sum(labels[t]["label"] == 1 for t in splits[name]),
               "fail": sum(labels[t]["label"] == 0 for t in splits[name])}
        for name in ("train", "dev", "test")
    }


# ---------------------------------------------------------------------------
# Part C and D: judge runs
# ---------------------------------------------------------------------------


def _use_saved_inputs() -> None:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    os.environ["CARTWHEEL_JUDGE_TRACE_SOURCE"] = str(INPUTS)


def _docetl_classify(model: str):
    """Call the helper's DocETL map directly.

    scale.classify_store only enables DocETL when an OpenAI or Gemini key is
    set; LiteLLM inside DocETL routes Claude models with ANTHROPIC_API_KEY.
    The returned batch keeps the judge critiques.
    """
    from analysis.helpers import scale

    return lambda prompt, ids: scale._run_docetl_map(prompt, ids, model)


def run_development(mode: str, prompt_path: str) -> dict:
    from analysis.helpers import register_judge

    _use_saved_inputs()
    record = register_judge(
        mode=mode,
        prompt_text=Path(prompt_path).read_text(),
        judge_model=JUDGE_MODEL,
    )
    judge_id = record["judge_id"]
    return resume_development(judge_id)


def resume_development(judge_id: str) -> dict:
    """Run (or resume) a registered judge on dev and save the metrics."""
    from analysis.helpers import judge_alignment, run_judge

    _use_saved_inputs()
    run_judge(judge_id, split="dev", batch_size=10, classify=_docetl_classify(JUDGE_MODEL))
    development = judge_alignment(judge_id, split="dev")
    out = REPORT_DIR / f"dev-{judge_id}.json"
    out.write_text(json.dumps({"judge_id": judge_id, "model": JUDGE_MODEL, **development}, indent=1))
    return development


def run_test(judge_id: str) -> dict:
    from analysis.helpers import freeze_judge, judge_alignment, run_judge
    from analysis.helpers.tools import _load_judge

    _use_saved_inputs()
    if _load_judge(judge_id).get("status") != "frozen":
        freeze_judge(judge_id)
    run_judge(judge_id, split="test", batch_size=10, classify=_docetl_classify(JUDGE_MODEL))
    test = judge_alignment(judge_id, split="test")
    out = REPORT_DIR / f"test-{judge_id}.json"
    out.write_text(json.dumps({"judge_id": judge_id, "model": JUDGE_MODEL, **test}, indent=1))
    return test


def recompute(judge_id: str, split: str) -> dict:
    """Recompute TPR, TNR and Wilson intervals from saved predictions only."""
    import math

    judge = json.loads((ROOT / "analysis" / "state" / "judges" / f"{judge_id}.json").read_text())
    preds = judge["predictions"][judge["prompt_hash"]]
    ids = json.loads((ROOT / "analysis" / "state" / "splits.json").read_text())[judge["mode"]][split]
    labels = _hw5_labels()
    tp = sum(labels[t]["label"] == 1 and preds[t] == 1 for t in ids)
    fn = sum(labels[t]["label"] == 1 and preds[t] == 0 for t in ids)
    tn = sum(labels[t]["label"] == 0 and preds[t] == 0 for t in ids)
    fp = sum(labels[t]["label"] == 0 and preds[t] == 1 for t in ids)

    def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
        p = k / n
        d = 1 + z * z / n
        c = (p + z * z / (2 * n)) / d
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
        return [round(c - h, 3), round(c + h, 3)]

    return {"TP": tp, "FN": fn, "TN": tn, "FP": fp,
            "TPR": round(tp / (tp + fn), 3), "TPR_CI": wilson(tp, tp + fn),
            "TNR": round(tn / (tn + fp), 3), "TNR_CI": wilson(tn, tn + fp)}


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "export-labels":
        rows = export_labels()
        print(len(rows), "labels;", sum(r["label"] == 1 for r in rows), "Pass,",
              sum(r["label"] == 0 for r in rows), "Fail")
    elif cmd == "prepare":
        print(len(prepare_inputs()), "input records")
    elif cmd == "split":
        split_data()
        print(json.dumps(split_counts(), indent=1))
    elif cmd == "dev":
        print(json.dumps(run_development(MODE, args[0]), indent=1))
    elif cmd == "resume-dev":
        print(json.dumps(resume_development(args[0]), indent=1))
    elif cmd == "test":
        print(json.dumps(run_test(args[0]), indent=1))
    elif cmd == "recompute":
        print(json.dumps(recompute(args[0], args[1]), indent=1))
    else:
        raise SystemExit(f"unknown command {cmd}")
