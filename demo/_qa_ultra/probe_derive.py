"""反硬编码自测：程序化派生必须跟随 semantic 字段变化。

做法：读取 demo/semantic.json，深拷贝后改写关键字段
（cup -> book、tags 改写、ocr 文本改写、属性改写），
调用 derive_micro_card / derive_answer_card 验证输出随字段变化，
且旧答案词不再残留。若任何卡片仍是写死的「杯/桌/碟/MUG」，本脚本会 FAIL。

这不是验收，只是实现方留证。运行：python demo/_qa_ultra/probe_derive.py
"""

import copy
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "src"))
from ultra_read import (  # noqa: E402
    derive_answer_card, derive_full_card, derive_micro_card,
)

semantic = json.loads((BASE / "demo" / "semantic.json").read_text(encoding="utf-8"))
mutated = copy.deepcopy(semantic)

# 改写字段：cup -> book，attributes 换掉，tags 换掉，ocr 文本换掉
mutated["objects"][0]["category"] = "book"
mutated["objects"][0]["attributes"] = ["paper", "blue", "hardcover"]
mutated["caption"]["tags"] = ["library", "book", "shelf"]
mutated["caption"]["short"] = "一本蓝色精装书放在书架上"
mutated["ocr"]["texts"][0]["content"] = "NEWS"

fails = []


def check(name, original, changed, must_contain, must_not_contain=()):
    ok = True
    if changed == original:
        print("FAIL %-28s 卡片未随字段变化（仍是原值）: %s" % (name, changed))
        ok = False
    for token in must_contain:
        if token not in changed:
            print("FAIL %-28s 缺少新词 %r: %s" % (name, token, changed))
            ok = False
    for token in must_not_contain:
        if token in changed:
            print("FAIL %-28s 残留旧硬编码词 %r: %s" % (name, token, changed))
            ok = False
    if ok:
        print("PASS %-28s -> %s" % (name, changed))
    else:
        fails.append(name)


for style in ("keywords", "minimal", "structured", "tags_relation"):
    original = derive_micro_card(semantic, style)
    changed = derive_micro_card(mutated, style)
    check("L0/%s" % style, original, changed,
          must_contain=("book",), must_not_contain=("cup",))

for intent in ("describe", "objects", "ocr"):
    original = derive_answer_card(semantic, intent)
    changed = derive_answer_card(mutated, intent)
    if intent == "ocr":
        check("L1/%s" % intent, original, changed,
              must_contain=("NEWS",), must_not_contain=("MUG",))
    else:
        check("L1/%s" % intent, original, changed,
              must_contain=("book",), must_not_contain=("cup",))

# L2 必须原样取 caption.short（程序化跟随，不硬编码）
original_full = derive_full_card(semantic)
changed_full = derive_full_card(mutated)
check("L2/full", original_full, changed_full,
      must_contain=("一本蓝色精装书放在书架上",), must_not_contain=("陶瓷杯",))

print("\n%d checked, %d FAIL" % (
    len(("keywords", "minimal", "structured", "tags_relation")) + 4, len(fails)))
if fails:
    print("FAIL 列表: %s" % ", ".join(fails))
    raise SystemExit(1)
print("反硬编码自测结论：全部卡片均随字段变化，未发现写死答案词。")
