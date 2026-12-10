"""C4 独立反硬编码验收（自建脚本，不运行实现成员的 probe_derive.py）。

做法：深拷贝 demo/semantic.json，改写关键字段为全新场景
（cup->book、attributes 换 paper/blue/hardcover、tags 换 shelf/library、
ocr 文本换 NEWS、caption.short 换"一本蓝色精装书放在书架上"），
调 ultra_read 各 derive_* 函数，验证：
  1) 输出跟随新字段变化；
  2) 新词出现、旧硬编码词（杯/桌/碟/MUG/cup/table/saucer）不残留；
  3) 映射缺失回退原英文串并标 (未映射)，不造词。
"""

import copy
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "src"))

from ultra_read import derive_answer_card, derive_full_card, derive_micro_card  # noqa: E402

sem = json.loads((BASE / "demo" / "semantic.json").read_text(encoding="utf-8"))
mut = copy.deepcopy(sem)

# 改写为新场景
mut["objects"][0]["category"] = "book"
mut["objects"][0]["attributes"] = ["paper", "blue", "hardcover"]
mut["objects"][1]["category"] = "shelf"
mut["objects"][2]["category"] = "bookshelf"
mut["caption"]["tags"] = ["shelf", "library", "book"]
mut["caption"]["short"] = "一本蓝色精装书放在书架上"
mut["ocr"]["texts"][0]["content"] = "NEWS"
mut["ocr"]["texts"][1]["content"] = "BOOK"

OLD_WORDS = ("杯", "桌", "碟", "MUG", "cup", "table", "saucer", "热气")
NEW_HINT = {
    ("L0_micro", "keywords"): ["book", "未映射"],
    ("L0_micro", "minimal"): ["book", "未映射"],
    # structured 只取 _PREFIX_ATTRS 短属性白名单(颜色/材质)，paper/hardcover 不在白名单属设计如此
    ("L0_micro", "structured"): ["book", "blue"],
    ("L0_micro", "tags_relation"): ["book", "shelf"],
    ("L1_answer", "describe"): ["book", "未映射"],
    ("L1_answer", "objects"): ["book", "未映射"],
    ("L1_answer", "ocr"): ["NEWS", "BOOK"],
    ("L1_answer", "spatial"): ["未映射"],
}

fails = []
rows = []


def check(layer, name, original, changed, must_contain, must_not=OLD_WORDS):
    ok = True
    reasons = []
    if changed == original:
        ok = False
        reasons.append("输出未随字段变化")
    for w in must_contain:
        if w not in changed:
            ok = False
            reasons.append("缺新词 %r" % w)
    for w in must_not:
        if w in changed:
            ok = False
            reasons.append("残留旧词 %r" % w)
    rows.append({
        "card": "%s/%s" % (layer, name), "original": original, "changed": changed,
        "must_contain": must_contain, "verdict": "PASS" if ok else "FAIL", "reasons": reasons,
    })
    print("[%s] %-24s -> %s%s" % (
        "PASS" if ok else "FAIL", "%s/%s" % (layer, name), changed,
        ("  !! " + ";".join(reasons)) if reasons else ""))
    if not ok:
        fails.append("%s/%s" % (layer, name))


for style in ("keywords", "minimal", "structured", "tags_relation"):
    o = derive_micro_card(sem, style)
    c = derive_micro_card(mut, style)
    check("L0_micro", style, o, c, NEW_HINT[("L0_micro", style)])

for intent in ("describe", "objects", "ocr", "spatial"):
    o = derive_answer_card(sem, intent)
    c = derive_answer_card(mut, intent)
    check("L1_answer", intent, o, c, NEW_HINT[("L1_answer", intent)])

# provenance / confidence 用独立字段改写验证
mut2 = copy.deepcopy(sem)
mut2["provenance"]["pipeline_name"] = "[QA] new-pipeline"
mut2["provenance"]["pipeline_version"] = "9.9.9"
mut2["caption"]["confidence"] = 0.50
for o in mut2["objects"]:
    o["confidence"] = 0.50
for t in mut2["ocr"]["texts"]:
    t["confidence"] = 0.50
check("L1_answer", "provenance", derive_answer_card(sem, "provenance"),
      derive_answer_card(mut2, "provenance"), ["new-pipeline", "9.9.9"], must_not=())
check("L1_answer", "confidence", derive_answer_card(sem, "confidence"),
      derive_answer_card(mut2, "confidence"), ["0.50"], must_not=())

# L2 caption.short 原样跟随
check("L2_full", "caption_short", derive_full_card(sem), derive_full_card(mut),
      ["一本蓝色精装书放在书架上"], must_not=("陶瓷杯", "木桌"))

# 映射缺失回退专项：全新未映射类别不得造中文词
mut3 = copy.deepcopy(sem)
mut3["objects"][0]["category"] = "spaceship"
mut3["caption"]["tags"] = ["galaxy"]
out3 = derive_micro_card(mut3, "keywords")
fallback_ok = ("spaceship(未映射)" in out3 and "galaxy(未映射)" in out3)
rows.append({"card": "FALLBACK/未映射回退", "original": "", "changed": out3,
             "must_contain": ["spaceship(未映射)", "galaxy(未映射)"],
             "verdict": "PASS" if fallback_ok else "FAIL", "reasons": [] if fallback_ok else ["未标未映射或造词"]})
print("[%s] %-24s -> %s" % ("PASS" if fallback_ok else "FAIL", "FALLBACK/未映射回退", out3))
if not fallback_ok:
    fails.append("FALLBACK")

verdict = "PASS" if not fails else "FAIL"
print("\n%d checked, %d FAIL" % (len(rows), len(fails)))
print("C4 反硬编码结论：%s ; FAIL列表=%s" % (verdict, fails))

payload = {"verdict": verdict, "checked": len(rows), "fails": fails, "rows": rows}
(BASE / "demo" / "_qa_ultra" / "qa_derive_independent.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
_log_lines = [
    "[%s] %s -> %s" % (r["verdict"], r["card"], r["changed"]) for r in rows
]
_log_lines += ["", "%d checked, %d FAIL" % (len(rows), len(fails)),
               "C4 反硬编码结论：%s ; FAIL列表=%s" % (verdict, fails)]
(BASE / "demo" / "_qa_ultra" / "qa_derive_independent.log").write_text(
    "\n".join(_log_lines) + "\n", encoding="utf-8")

if fails:
    raise SystemExit(1)
