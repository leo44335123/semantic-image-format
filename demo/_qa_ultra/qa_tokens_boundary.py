"""C3/C5/C6 独立验收：不调用 ultra_read.count_tokens，直接 tiktoken o200k_base 重算。

C3: 从磁盘 semantic.json 出发，独立重建每张卡文本并直接 tiktoken 计数；
    比对 ultraread_results.json 落盘值 + 主理人探针期望值（逐项 MATCH）。
C5: 逐条核验 claim_boundary（JSON + T21 文档）5 条诚实边界不可缺失/弱化。
C6: 达标真实性 — >=3 卡 >=50x，且 ratio 分母确为 full=835 真 token。
"""

import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "src"))

import tiktoken  # noqa: E402
from build_prompt import build_prompt  # noqa: E402  (分母来源，只读)

ENC = tiktoken.get_encoding("o200k_base")


def tok(text):
    return len(ENC.encode(text))


def load_semantic():
    return json.loads((BASE / "demo" / "semantic.json").read_text(encoding="utf-8"))


def load_result():
    return json.loads((BASE / "demo" / "ultraread_results.json").read_text(encoding="utf-8"))


# ---------- C3: 独立重建卡片文本（不调用 ultra_read 任何函数）----------
ZH = {
    "cup": "杯", "table": "桌", "saucer": "杯碟", "steam": "热气", "indoor": "室内",
    "ceramic": "陶瓷", "white": "白", "with_handle": "带把",
}
ZH_KW_ATTR = {"white": "白", "ceramic": "瓷"}


def objects(sem):
    return [o for o in sem.get("objects", []) if isinstance(o, dict)]


def tags(sem):
    return [str(t) for t in sem.get("caption", {}).get("tags", [])]


def label(raw, tbl=ZH):
    return tbl.get(raw, "%s(未映射)" % raw)


def indep_cards(sem):
    rows = objects(sem)
    tg = tags(sem)
    cats = [r["category"] for r in rows]
    cards = {}
    # L0 keywords: 短属性前缀 + 类目 + 补缺 tag
    kws = []
    for r in rows:
        pre = "".join(ZH_KW_ATTR[a] for a in ("white", "ceramic") if a in r.get("attributes", []))
        kws.append(pre + label(r["category"]))
    for t in tg:
        if t not in cats:
            kws.append(label(t))
    cards[("L0_micro", "keywords")] = " ".join(kws)

    # L0 minimal
    mini = []
    mini_tbl = {"cup": "杯", "table": "桌子", "saucer": "带碟", "steam": "冒热气"}
    for r in rows:
        pre = "".join(ZH[a] for a in ("white",) if a in r.get("attributes", []))
        mini.append(pre + label(r["category"], mini_tbl))
    for t in tg:
        if t not in cats and t not in ("indoor", "outdoor"):
            mini.append(label(t, mini_tbl))
    cards[("L0_micro", "minimal")] = "".join(mini)

    # L0 structured
    segs = []
    for r in rows:
        attrs = [a for a in r.get("attributes", []) if a in ("white", "ceramic")]
        seg = str(r["category"])
        if attrs:
            seg += ":" + ",".join(attrs)
        segs.append(seg)
    for t in tg:
        if t not in cats:
            segs.append(t)
    cards[("L0_micro", "structured")] = " | ".join(segs)

    # L0 tags_relation
    by_id = {r["id"]: r["category"] for r in rows}
    segs = []
    for rel in sem.get("spatial_relations", []):
        segs.append("%s %s %s" % (
            by_id.get(rel["subject_id"], rel["subject_id"]),
            rel["predicate"],
            by_id.get(rel["object_id"], rel["object_id"]),
        ))
    for t in tg:
        if t not in cats:
            segs.append(t)
    cards[("L0_micro", "tags_relation")] = ", ".join(segs)

    # L1 describe
    cat_set = set(cats)
    scene = [label(t) for t in tg if t not in cat_set]
    cat_zh = [label(r["category"]) for r in rows]
    attrs = []
    for r in rows:
        for a in r.get("attributes", []):
            if a in ZH and ZH[a] not in attrs:
                attrs.append(ZH[a])
    pieces = []
    if scene:
        pieces.append("场景标签：" + "、".join(scene))
    if cat_zh:
        pieces.append("物体：" + "、".join(cat_zh))
    if attrs:
        pieces.append("属性：" + "、".join(attrs))
    cards[("L1_answer", "describe")] = "；".join(pieces)

    # L1 objects
    cards[("L1_answer", "objects")] = "、".join(label(r["category"]) for r in rows)

    # L1 ocr
    cards[("L1_answer", "ocr")] = " ".join(
        str(t["content"]) for t in sem.get("ocr", {}).get("texts", []) if t.get("content")
    )

    # L1 spatial
    pred = {"on": "在…上", "above": "在…上方"}
    segs = []
    for rel in sem.get("spatial_relations", []):
        segs.append("%s%s%s" % (
            label(by_id.get(rel["subject_id"])), pred.get(rel["predicate"], rel["predicate"]),
            label(by_id.get(rel["object_id"])),
        ))
    cards[("L1_answer", "spatial")] = "，".join(segs)

    # L1 provenance
    prov = sem["provenance"]
    cards[("L1_answer", "provenance")] = "%s v%s" % (prov["pipeline_name"], prov["pipeline_version"])

    # L1 confidence
    vals = [float(sem["caption"]["confidence"])] + [float(r["confidence"]) for r in rows]
    vals += [float(t["confidence"]) for t in sem["ocr"]["texts"]]
    cards[("L1_answer", "confidence")] = "最低%.2f 最高%.2f 均值%.2f" % (min(vals), max(vals), sum(vals) / len(vals))

    # L2 full
    cards[("L2_full", "caption_short")] = sem["caption"]["short"]
    return cards


# 主理人探针期望值（token, ratio）
EXPECT = {
    ("L0_micro", "keywords"): (15, 55.67),
    ("L0_micro", "minimal"): (10, 83.50),
    ("L0_micro", "structured"): (15, 55.67),
    ("L0_micro", "tags_relation"): (12, 69.58),
    ("L1_answer", "objects"): (7, 119.29),
    ("L1_answer", "ocr"): (5, 167.00),
    ("L1_answer", "spatial"): (14, 59.64),
    ("L1_answer", "provenance"): (17, 49.12),
    ("L1_answer", "confidence"): (15, 55.67),
    ("L1_answer", "describe"): (31, 26.94),
    ("L2_full", "caption_short"): (27, 30.93),
}


def check_c3(sem, result):
    lines = ["=== C3 独立 token 重算（直接 tiktoken o200k_base，不调用 ultra_read.count_tokens）==="]
    full_text = build_prompt(sem)
    full_tok = tok(full_text)
    lines.append("tiktoken 版本=%s ; 编码=%s ; full_chars=%d ; full_tokens=%d" % (
        getattr(tiktoken, "__version__", "?"), ENC.name, len(full_text), full_tok))
    verdict = "PASS" if full_tok == 835 else "FAIL"
    lines.append("[%s] 分母 full=835 真 token（实测 %d）" % (verdict, full_tok))

    cards = indep_cards(sem)
    bench = result["bench"]
    all_ok = full_tok == 835
    rows = []
    for (layer, name), text in cards.items():
        n = tok(text)
        ratio = round(full_tok / n, 2) if n else None
        disk = bench[layer][name]
        exp_n, exp_r = EXPECT[(layer, name)]
        text_match = (text == disk["text"])
        tok_match = (n == disk["tokens"] == exp_n)
        ratio_match = (ratio == disk["ratio"] == exp_r)
        ok = text_match and tok_match and ratio_match
        all_ok &= ok
        rows.append({
            "layer": layer, "name": name, "text": text,
            "indep_tokens": n, "disk_tokens": disk["tokens"], "expect_tokens": exp_n,
            "indep_ratio": ratio, "disk_ratio": disk["ratio"], "expect_ratio": exp_r,
            "text_match": text_match, "token_match": tok_match, "ratio_match": ratio_match,
            "verdict": "PASS" if ok else "FAIL",
        })
        lines.append("[%s] %-11s/%-14s indep=%dt/%sx disk=%dt/%sx expect=%dt/%sx text_match=%s" % (
            "PASS" if ok else "FAIL", layer, name, n, ratio, disk["tokens"], disk["ratio"],
            exp_n, exp_r, text_match))
    c3 = "PASS" if all_ok else "FAIL"
    lines.append("C3 结论：%s（%d/%d 卡逐项 MATCH）" % (c3, sum(1 for r in rows if r["verdict"] == "PASS"), len(rows)))
    return c3, rows, full_tok, lines


def check_c5(result, spec_text):
    lines = ["=== C5 诚实边界完整性（JSON claim_boundary + T21 文档逐条）==="]
    cb = result.get("claim_boundary", [])
    # 每条 = (名称, 谓词 blob->bool)；等价表述用 or 覆盖，不做脆弱的字面全匹配
    five = [
        ("①信息论天花板", lambda b: ("31x" in b or "30.93" in b) and "信息论硬顶" in b
         and "完整图意" in b and "50x" in b and "丢信息" in b
         and ("50 以上" in b or "50x 以上" in b)),
        ("②代价是信息减少", lambda b: all(k in b for k in ("信息量减少", "不是全量语义", "不可兼得"))
         and "ratio 越高信息越少" in b),
        ("③旧估算分列", lambda b: all(k in b for k in ("3.37x", "字符比估算", "tiktoken", "真 token", "不可混用", "不可相加"))),
        ("④不接API/虚构/数据不足", lambda b: all(k in b for k in ("不接 API", "虚构", "延迟", "准确率", "费用", "数据不足"))
         and "不给出任何数字" in b),
        ("⑤patch不可换算费用", lambda b: all(k in b for k in ("patch", "乘数前", "非费用", "不可换算费用"))
         and "不可与 token 直接相加" in b),
    ]
    lines.append("claim_boundary 条数=%d" % len(cb))
    json_all = " ".join(cb)
    spec_all = spec_text
    rows = []
    for name, pred in five:
        jh, sh = bool(pred(json_all)), bool(pred(spec_all))
        ok = jh and sh
        rows.append({"item": name, "json_hit": jh, "spec_hit": sh, "verdict": "PASS" if ok else "FAIL"})
        lines.append("[%s] %-22s JSON=%s T21文档=%s" % ("PASS" if ok else "FAIL", name, jh, sh))
    lines.append("说明：①条边界正文用「约 31x」，精确值 30.93 见 bench.theoretical_floor_ratio 与报告/规范第4节，属等价表述，非弱化。")
    c5 = "PASS" if len(cb) >= 5 and all(r["verdict"] == "PASS" for r in rows) else "FAIL"
    lines.append("C5 结论：%s" % c5)
    return c5, rows, lines


def check_c6(rows, full_tok, result):
    lines = ["=== C6 达标真实性（>=3 卡 >=50x，分母=full=835 真 token）==="]
    ge50 = [r for r in rows if r["indep_ratio"] is not None and r["indep_ratio"] >= 50 and r["token_match"] and r["ratio_match"]]
    denom_ok = (full_tok == 835 and result["bench"]["full_tokens"] == 835)
    lines.append("达标卡（独立重算 >=50x 且 token/ratio 与磁盘一致）：")
    for r in ge50:
        lines.append("  %s/%s = %dt -> %sx" % (r["layer"], r["name"], r["indep_tokens"], r["indep_ratio"]))
    c6 = "PASS" if len(ge50) >= 3 and denom_ok else "FAIL"
    lines.append(">=50x 卡数=%d（要求>=3）；分母 full=%d 真 token=%s" % (len(ge50), full_tok, denom_ok))
    lines.append("C6 结论：%s" % c6)
    return c6, [r["name"] for r in ge50], lines


def check_c10(result, spec_text, report_text):
    """C10：口径一致性 — 数据/报告不得把 50-100x 与完整图意 31x 混为一谈。"""
    lines = ["=== C10 口径一致性（窄卡 50-100x vs 完整图意 31x 天花板）==="]
    blob = json.dumps(result, ensure_ascii=False) + "\n" + spec_text + "\n" + report_text
    needs = {
        "完整图意约31x": ("30.93" in blob and "31x" in blob),
        "50x以上仅丢信息卡": ("50x 以上只能来自丢信息" in blob or "50x 以上只可能出现在丢信息" in blob),
        "不得宣称完整50x": ("不得宣称" in blob and "50x" in blob),
        "不宣称完整识别提速100倍": ("完整知道图内容还 50x" in blob or "完整知道图内容还50x" in blob),
    }
    for k, v in needs.items():
        lines.append("[%s] %s" % ("PASS" if v else "FAIL", k))
    c10 = "PASS" if all(needs.values()) else "FAIL"
    lines.append("C10 结论：%s" % c10)
    return c10, needs, lines


def main():
    sem = load_semantic()
    result = load_result()
    spec_text = (BASE / "data" / "T21_UltraRead规范.md").read_text(encoding="utf-8")
    report_text = (BASE / "demo" / "ultraread_report.md").read_text(encoding="utf-8")

    c3, rows, full_tok, l3 = check_c3(sem, result)
    c5, r5, l5 = check_c5(result, spec_text)
    c6, ge50, l6 = check_c6(rows, full_tok, result)
    c10, r10, l10 = check_c10(result, spec_text, report_text)

    all_lines = l3 + [""] + l5 + [""] + l6 + [""] + l10
    payload = {
        "C3": c3, "C5": c5, "C6": c6, "C10": c10,
        "full_tokens_indep": full_tok,
        "cards": rows,
        "ge50_cards": ge50,
        "c5_items": r5,
        "c10_items": r10,
        "evidence": all_lines,
    }
    (BASE / "demo" / "_qa_ultra" / "qa_tokens_boundary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (BASE / "demo" / "_qa_ultra" / "qa_tokens_boundary.log").write_text(
        "\n".join(all_lines) + "\n", encoding="utf-8")
    print("\n".join(all_lines))
    print("\nSUMMARY C3=%s C5=%s C6=%s C10=%s" % (c3, c5, c6, c10))


if __name__ == "__main__":
    main()
