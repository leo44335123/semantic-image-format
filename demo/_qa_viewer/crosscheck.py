"""C9 cross-check: JS slice vs Python fast_read, plus token-diff root cause.

Compares fields / needs_pixel_fallback / intent / data_status across 16 questions
x 2 semantics. Token numbers are analysed separately: the same field object is
serialized by Python and by JS, and the differing character positions are
reported so the 2-token delta can be attributed rather than guessed.
"""
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import fast_read  # noqa: E402


def estimate_from_serialized_text(text):
    """Same published rule as fast_read.estimate_tokens, applied to a literal string."""
    return math.ceil(sum(1.5 if fast_read._is_cjk(c) else 0.3 for c in text))


def to_js_number_style(text):
    """Python json.dumps writes integral floats as 0.0/1.0; JS JSON.stringify writes 0/1."""
    # Restrict the lookahead to JSON structural delimiters, so string values
    # such as schema_version "1.0.0" are not mangled.
    return re.sub(r"(?<![\d.])(\d+)\.0(?=[,\]\}]|$)", r"\1", text)

OUT = ROOT / "demo" / "_qa_viewer"
js_data = json.loads((OUT / "js_intents.json").read_text(encoding="utf-8"))
questions = js_data["questions"]
sem_files = {"sample": "demo/semantic.json", "sample_ai": "demo/semantic_ai.json"}

rows = []
mismatches = []
for key, sem_path in sem_files.items():
    semantic = json.loads((ROOT / sem_path).read_text(encoding="utf-8"))
    for q in questions:
        js = js_data["results"][key][q]
        intent = fast_read.classify_intent(q)
        py = fast_read.slice_semantic(semantic, intent, 0.7)
        same_fields = js["fields"] == py["fields"]
        same_fallback = js["needs_pixel_fallback"] == py["needs_pixel_fallback"]
        same_intent = js["intent"] == py["intent"]
        same_status = js["data_status"] == py["data_status"]
        same_budget = js["truncated_by_budget"] == py["truncated_by_budget"]
        py_serialization = json.dumps(
            py["fields"], ensure_ascii=False, separators=(",", ":")
        )
        js_serialization = js["_js_fields_json"]
        # Prove the delta by applying the published estimator to each literal
        # serialization, then by converting Python's float style to JS style.
        est_py_text = estimate_from_serialized_text(py_serialization)
        est_js_text = estimate_from_serialized_text(js_serialization)
        converted = to_js_number_style(py_serialization)
        token_explained = (
            est_py_text == py["token_estimate"]
            and est_js_text == js["token_estimate"]
            and converted == js_serialization
            and estimate_from_serialized_text(converted) == js["token_estimate"]
        )
        diffs = []
        if py_serialization != js_serialization:
            i = 0
            while i < min(len(py_serialization), len(js_serialization)):
                if py_serialization[i] != js_serialization[i]:
                    start = max(0, i - 24)
                    diffs.append({
                        "position": i,
                        "python": py_serialization[start:i + 24],
                        "javascript": js_serialization[start:i + 24],
                    })
                    break
                i += 1
        row = {
            "semantic": key,
            "question": q,
            "intent_py": intent,
            "intent_js": js["intent"],
            "fields_equal": same_fields,
            "fallback_equal": same_fallback,
            "intent_equal": same_intent,
            "status_equal": same_status,
            "budget_equal": same_budget,
            "token_py": py["token_estimate"],
            "token_js": js["token_estimate"],
            "token_delta": js["token_estimate"] - py["token_estimate"],
            "estimate_from_py_serialization": est_py_text,
            "estimate_from_js_serialization": est_js_text,
            "py_text_converted_to_js_equals_js_text": converted == js_serialization,
            "token_explained_by_format_only": token_explained,
            "serialization_diff": diffs,
        }
        rows.append(row)
        if not (same_fields and same_fallback and same_intent and same_status and same_budget):
            mismatches.append(row)

summary = {
    "comparisons": len(rows),
    "fields_mismatches": sum(1 for r in rows if not r["fields_equal"]),
    "fallback_mismatches": sum(1 for r in rows if not r["fallback_equal"]),
    "intent_mismatches": sum(1 for r in rows if not r["intent_equal"]),
    "status_mismatches": sum(1 for r in rows if not r["status_equal"]),
    "budget_mismatches": sum(1 for r in rows if not r["budget_equal"]),
    "token_differing_rows": [r for r in rows if r["token_delta"] != 0],
    "all_token_diffs_explained_by_serialization": all(
        r["token_explained_by_format_only"] for r in rows if r["token_delta"] != 0
    ),
    "mismatches": mismatches,
}
(OUT / "crosscheck_results.json").write_text(
    json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(json.dumps({
    "comparisons": summary["comparisons"],
    "fields_mismatches": summary["fields_mismatches"],
    "fallback_mismatches": summary["fallback_mismatches"],
    "intent_mismatches": summary["intent_mismatches"],
    "status_mismatches": summary["status_mismatches"],
    "budget_mismatches": summary["budget_mismatches"],
    "token_differing_rows": [
        {"semantic": r["semantic"], "intent": r["intent_py"],
         "py": r["token_py"], "js": r["token_js"], "delta": r["token_delta"],
         "explained": r["token_explained_by_format_only"],
         "diff": r["serialization_diff"]}
        for r in summary["token_differing_rows"]
    ],
    "all_explained": summary["all_token_diffs_explained_by_serialization"],
}, ensure_ascii=False, indent=2))
sys.exit(1 if mismatches else 0)
