# -*- coding: utf-8 -*-
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
J = os.path.join(ROOT,"demo","efficiency_results.json")
T19 = os.path.join(ROOT,"data","T19_效率对比报告.md")
REP = os.path.join(ROOT,"demo","efficiency_report.md")
res = json.load(open(J,encoding="utf-8"))
t19 = open(T19,encoding="utf-8").read()
rep = open(REP,encoding="utf-8").read()
checks=[]
def ck(name, cond, note=""): checks.append({"item":name,"pass":bool(cond),"note":note})

# ---- C4 JSON structure ----
for f in ["data_status","token_method","vision_method"]:
    ck(f"C4 top-level {f}", f in res and res[f])
ck("C4 data_status 示例/虚构", res.get("data_status")=="示例/虚构")
ck("C4 token_method real", "o200k_base" in res.get("token_method","") and "real" in res.get("token_method",""))
full=res["token_comparison"]["full"]
ck("C4 full real_tokens & old_estimate 分列", "real_tokens" in full and "old_estimate_tokens" in full,
   f"real={full.get('real_tokens')} old={full.get('old_estimate_tokens')}")
for intent,row in res["token_comparison"]["intents"].items():
    ck(f"C4 {intent} compact/rendered real+old 分列",
       all(k in row for k in ["compact_real_tokens","compact_old_estimate_tokens","rendered_real_tokens"]),
       f"compact_real={row.get('compact_real_tokens')} old={row.get('compact_old_estimate_tokens')}")
for s in res["vision_model"]["samples"]:
    ck(f"C4 patch {s['width']}x{s['height']} billable None", s.get("billable_tokens") is None and s.get("multiplier") is None)
ck("C4 multiplier 数据不足标注", "数据不足" in res["vision_model"]["multiplier_note"])
ck("C4 honest_boundaries count>=5", len(res.get("honest_boundaries",[]))>=5, f"count={len(res.get('honest_boundaries',[]))}")
ck("C4 json.load OK", True)

# ---- C5 honest boundaries in JSON+T19 ----
hb="\n".join(res.get("honest_boundaries",[]))
ck("C5-1 小图未必更省(JSON)", "未必更省" in hb or "未必更省" in t19)
ck("C5-1 小图未必更省(T19)", "未必更省" in t19)
ck("C5-2 渲染更贵/反转 ocr337>144(JSON)", "337" in hb and "144" in hb and ("反转" in hb or "多于" in hb))
ck("C5-2 渲染反转(T19)", "反转" in t19 and "337" in t19 and "144" in t19)
ck("C5-3 视觉规则建模非API实测(JSON)", "建模" in hb and "不是 API 实测账单" in hb)
ck("C5-3 视觉规则建模非API实测(T19)", "建模" in t19 and "非 API" in t19)
ck("C5-4 延迟/准确率/费用数据不足无数字(JSON)", "数据不足" in hb and "推理延迟" in hb and "不给出数字" in hb)
ck("C5-4 数据不足(T19)", "数据不足" in t19 and "推理延迟" in t19 and "不给出" in t19)
ck("C5-5 适用/不适用矩阵存在(JSON报告)", "适用 / 不适用矩阵" in rep)
ck("C5-5 适用/不适用矩阵存在(T19)", "适用 / 不适用矩阵" in t19)
ck("C5 512图256patches量级警示", "256" in hb and "256" in t19 and "patches" in hb)

# ---- C9 report content ----
ck("C9 需求-实现映射表", "需求" in t19 and "实现位置" in t19 and "验收判据" in t19)
ck("C9 真实vs旧估算并列表", "真实压缩比" in t19 and "旧估算" in t19 and "紧凑真 token" in t19)
ck("C9 差异原因估算口径vsBPE", "BPE" in t19 and "1.5" in t19 and "0.3" in t19)
ck("C9 适用/不适用矩阵", "适用 / 不适用矩阵" in t19)
ck("C9 复现命令", "python src/efficiency_bench.py" in t19 and "sha256sum -c DELIVERABLES_T19.sha256" in t19)
ck("C9 时间戳shell实取", "date -Iseconds" in t19 and res.get("generated_at"))
ck("C9 T19含mtime+SHA256磁盘实测", "stat -c %y" in t19 and "SHA256" in t19 and "ab9fb81c" in t19)

fails=[c for c in checks if not c["pass"]]
out={"total":len(checks),"passed":len(checks)-len(fails),"failed":len(fails),"all_pass":not fails,"checks":checks}
json.dump(out,open(os.path.join(ROOT,"demo","_qa_efficiency","probe_C4_C5_C9.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print(f"C4/C5/C9 total={len(checks)} passed={len(checks)-len(fails)} failed={len(fails)}")
for c in checks: print(("PASS " if c["pass"] else "FAIL ")+c["item"]+(" | "+c["note"] if c["note"] else ""))
