# -*- coding: utf-8 -*-
"""C3 独立重算真实 token：直接调 tiktoken o200k_base，不调用实现模块的 count_real_tokens。"""
import json, math, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
import tiktoken
from build_prompt import build_prompt
from fast_read import BENCH_INTENTS, slice_semantic, render_fast_prompt

enc = tiktoken.get_encoding("o200k_base")  # 独立于实现 _encoding()
def real(t): return len(enc.encode(t))

with open(os.path.join(ROOT, "demo", "semantic.json"), encoding="utf-8") as f:
    semantic = json.load(f)
with open(os.path.join(ROOT, "demo", "efficiency_results.json"), encoding="utf-8") as f:
    res = json.load(f)

c = res["token_comparison"]
checks = []
def chk(name, expected, measured):
    checks.append({"item": name, "expected_json": expected, "recomputed": measured,
                   "match": expected == measured})

# full
full_text = build_prompt(semantic)
chk("full.real_tokens", c["full"]["real_tokens"], real(full_text))
chk("full.chars", c["full"]["chars"], len(full_text))
# intents
for intent in BENCH_INTENTS:
    sliced = slice_semantic(semantic, intent, min_confidence=0.7)
    compact = json.dumps(sliced["fields"], ensure_ascii=False, separators=(",", ":"))
    rendered = render_fast_prompt(sliced)
    row = c["intents"][intent]
    chk(f"{intent}.compact_real_tokens", row["compact_real_tokens"], real(compact))
    chk(f"{intent}.rendered_real_tokens", row["rendered_real_tokens"], real(rendered))
    chk(f"{intent}.compact_chars", row["compact_chars"], len(compact))
    chk(f"{intent}.rendered_chars", row["rendered_chars"], len(rendered))
# vision patches independent math
for s in res["vision_model"]["samples"]:
    chk(f"patch_{s['width']}x{s['height']}", s["patch_count"],
        math.ceil(s["width"]/s["patch"])*math.ceil(s["height"]/s["patch"]))
# honest boundary specific claims
chk("h1_ocr_rendered_gt_256", True, real(render_fast_prompt(slice_semantic(semantic,"ocr",min_confidence=0.7))) > 256)

fails = [x for x in checks if not x["match"]]
out = {"tiktoken_version": getattr(tiktoken,"__version__","n/a"),
       "encoding": "o200k_base",
       "total_checks": len(checks), "matched": len(checks)-len(fails), "failed": len(fails),
       "all_match": len(fails)==0, "checks": checks}
with open(os.path.join(ROOT,"demo","_qa_efficiency","probe_C3_tokens.json"),"w",encoding="utf-8") as f:
    json.dump(out,f,ensure_ascii=False,indent=2)
print("tiktoken", out["tiktoken_version"], "checks", out["total_checks"], "matched", out["matched"], "failed", out["failed"])
for x in checks:
    print(("MATCH " if x["match"] else "FAIL  ")+f"{x['item']}: json={x['expected_json']} recomputed={x['recomputed']}")
