"""QA 独立验证：C4 置信度门控 + token 预算 + 诚实边界渲染。"""
import copy
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from sif_core import decode_bytes  # noqa: E402
from fast_read import (  # noqa: E402
    slice_semantic, render_fast_prompt, estimate_tokens,
)

_, sem = decode_bytes((ROOT / "demo" / "sample.sif").read_bytes())
fails = []

print("=== C4-1 低置信度注入门控 ===")
# 注入一个 confidence=0.55 的对象 + 一条 0.55 的 OCR 文本
inj = copy.deepcopy(sem)
inj["objects"].append({"id": "obj-low", "category": "cup", "confidence": 0.55,
                       "bbox_2d": {"format": "xyxy", "coords_norm": [0, 0, 1, 1],
                                   "coords_px": [0, 0, 63, 63]}, "attributes": []})
inj["ocr"]["texts"].append({"id": "txt-low", "content": "FAINT", "confidence": 0.55,
                            "language": "en", "text_type": "label"})
sl_obj = slice_semantic(inj, "objects", min_confidence=0.7)
fb_obj = sl_obj["needs_pixel_fallback"]
kept_cats = [o.get("category") for o in sl_obj["fields"]["objects"]]
c1 = any("objects[3].confidence=0.55" in x for x in fb_obj)
c2 = "obj-low" not in [o.get("id") for o in sl_obj["fields"]["objects"]]
print(f"[{'OK' if c1 else 'FAIL'}] 低置信对象进 fallback: {fb_obj}")
print(f"[{'OK' if c2 else 'FAIL'}] 低置信对象被裁出 fields: kept={kept_cats}")
if not (c1 and c2):
    fails.append("objects gating")
sl_ocr = slice_semantic(inj, "ocr", min_confidence=0.7)
fb_ocr = sl_ocr["needs_pixel_fallback"]
c3 = any("ocr.texts[2].confidence=0.55" in x for x in fb_ocr)
c4 = "FAINT" not in [t.get("content") for t in sl_ocr["fields"]["ocr"]["texts"]]
print(f"[{'OK' if c3 else 'FAIL'}] 低置信OCR进 fallback: {fb_ocr}")
print(f"[{'OK' if c4 else 'FAIL'}] 低置信OCR被裁: kept={[t.get('content') for t in sl_ocr['fields']['ocr']['texts']]}")
if not (c3 and c4):
    fails.append("ocr gating")

print("\n=== C4-2 高置信度零回退 ===")
sl_clean = slice_semantic(sem, "objects", min_confidence=0.7)
print(f"[{'OK' if not sl_clean['needs_pixel_fallback'] else 'FAIL'}] 全高置信 fallback 为空: {sl_clean['needs_pixel_fallback']}")
if sl_clean["needs_pixel_fallback"]:
    fails.append("clean fallback not empty")

print("\n=== C4-3 token 预算裁剪 ===")
for mt in (12, 40, 100):
    sl = slice_semantic(sem, "describe", max_tokens=mt)
    et = sl["token_estimate"]
    ok_type = isinstance(sl, dict) and set(sl.keys()) == {
        "intent", "data_status", "fields", "needs_pixel_fallback",
        "token_estimate", "truncated_by_budget"}
    json_ok = True
    try:
        json.dumps(sl, ensure_ascii=False)
    except Exception:
        json_ok = False
    print(f"[mt={mt}] truncated={sl['truncated_by_budget']} est={et} "
          f"fallback={sl['needs_pixel_fallback']} struct_ok={ok_type} json_ok={json_ok}")
    if not (ok_type and json_ok):
        fails.append(f"budget mt={mt} struct")
sl12 = slice_semantic(sem, "describe", max_tokens=12)
c5 = sl12["truncated_by_budget"] is True
contain = [x for x in sl12["needs_pixel_fallback"] if "token预算裁剪" in x]
c6 = bool(contain)
print(f"[{'OK' if c5 else 'FAIL'}] mt=12 truncated_by_budget=True")
print(f"[{'OK' if c6 else 'FAIL'}] mt=12 fallback 含预算裁剪标注: {contain}")
if not (c5 and c6):
    fails.append("budget flags")

print("\n=== C4-4 render_fast_prompt 回看像素提示 ===")
p_conf = render_fast_prompt(sl_obj)
c7 = "回看像素" in p_conf
print(f"[{'OK' if c7 else 'FAIL'}] 置信度回退时提示回看像素")
if not c7:
    fails.append("render conf hint")
p_budget = render_fast_prompt(sl12)
c8 = "回看像素" in p_budget and "--max-tokens" in p_budget
print(f"[{'OK' if c8 else 'FAIL'}] 预算裁剪时提示回看像素+提高--max-tokens")
if not c8:
    fails.append("render budget hint")
p_clean = render_fast_prompt(sl_clean)
c9 = "回看像素" not in p_clean
print(f"[{'OK' if c9 else 'FAIL'}] 无回退时不误报回看像素")
if not c9:
    fails.append("render false hint")

print(f"\n=== C4 TOTAL fails={len(fails)}: {fails} ===")
sys.exit(0 if not fails else 1)
