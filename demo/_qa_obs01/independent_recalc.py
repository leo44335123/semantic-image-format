# -*- coding: utf-8 -*-
"""独立 QA 复算：从 JSON 明细重算全部统计，不 import 任何被验收脚本。
用法: python demo/_qa_obs01/independent_recalc.py <json_path>
"""
import sys, json, hashlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def sha(b): return hashlib.sha256(b).hexdigest()

def field(c, name):
    return c.get(name)

def stats(cases):
    statuses = Counter(c["status"] for c in cases)
    nonzero = [c["biterr"] for c in cases if c["biterr"] > 0]
    return {
        "total_cases": len(cases),
        "biterr_zero_count": sum(1 for c in cases if c["biterr"] == 0),
        "status_distribution": dict(sorted(statuses.items())),
        "ok_rs_corrected_positive_count": sum(
            1 for c in cases if c["status"] == "OK" and (c.get("rs_corrected") or 0) > 0),
        "rs_corrected_positive_any_status_count": sum(
            1 for c in cases if (c.get("rs_corrected") or 0) > 0),
        "rs_fail_count": statuses.get("RS_FAIL", 0),
        "not_found_count": statuses.get("NOT_FOUND", 0),
        "min_nonzero_biterr": min(nonzero) if nonzero else None,
        "max_biterr": max((c["biterr"] for c in cases), default=None),
    }

def main():
    path = Path(sys.argv[1])
    d = json.loads(path.read_text(encoding="utf-8"))
    g, c = d["grid_cases"], d["composite_cases"]
    s = d["summary"]
    fails = []
    def chk(name, cond, detail=""):
        tag = "PASS" if cond else "FAIL"
        print(f"[{tag}] {name}" + (f" | {detail}" if detail else ""))
        if not cond: fails.append(name)

    print("=== A. 交付 JSON 明细独立复算 ===")
    gs, cs = stats(g), stats(c)
    print("grid stats  :", json.dumps(gs, ensure_ascii=False))
    print("comp stats  :", json.dumps(cs, ensure_ascii=False))

    # 任务书/报告给出的期望值（容差 0）
    chk("grid 总数=520", gs["total_cases"] == 520, f"实测 {gs['total_cases']}")
    chk("grid 状态分布 OK322/RS_FAIL6/NOT_FOUND192",
        gs["status_distribution"] == {"NOT_FOUND":192,"OK":322,"RS_FAIL":6},
        str(gs["status_distribution"]))
    chk("grid biterr=0 数=322", gs["biterr_zero_count"] == 322, f"实测 {gs['biterr_zero_count']}")
    chk("grid OK且rs>0 =0", gs["ok_rs_corrected_positive_count"] == 0,
        f"实测 {gs['ok_rs_corrected_positive_count']}")
    chk("grid 任意状态 rs>0 =0", gs["rs_corrected_positive_any_status_count"] == 0,
        f"实测 {gs['rs_corrected_positive_any_status_count']}")
    chk("grid 最小非零 biterr=332", gs["min_nonzero_biterr"] == 332, f"实测 {gs['min_nonzero_biterr']}")
    chk("grid 最大 biterr=1176", gs["max_biterr"] == 1176, f"实测 {gs['max_biterr']}")

    # OK 档 biterr 必须全 0（雪崩判据）
    ok_nonzero = [x for x in g if x["status"]=="OK" and x["biterr"]>0]
    chk("grid OK档 biterr>0 组数=0", len(ok_nonzero)==0, f"实测 {len(ok_nonzero)}")

    # RS_FAIL / NOT_FOUND 的 biterr 区间
    rf = [x["biterr"] for x in g if x["status"]=="RS_FAIL"]
    nf = [x["biterr"] for x in g if x["status"]=="NOT_FOUND"]
    chk("RS_FAIL biterr 落在 332-431", rf and min(rf)==332 and max(rf)==431, f"min={min(rf) if rf else None} max={max(rf) if rf else None}")
    chk("NOT_FOUND biterr 落在 640-1176", nf and min(nf)==640 and max(nf)==1176, f"min={min(nf) if nf else None} max={max(nf) if nf else None}")
    # RS_FAIL 估计 t 必须恒为 64
    est = set(x.get("rs_decode_estimate_t_on_failure") for x in g if x["status"]=="RS_FAIL")
    chk("RS_FAIL 组 estimate_t 恒=64", est=={64}, f"实测集合 {est}")

    # 复合阳性对照
    chk("composite 总数=42", cs["total_cases"]==42, f"实测 {cs['total_cases']}")
    chk("composite 状态全 OK", cs["status_distribution"]=={"OK":42}, str(cs["status_distribution"]))
    chk("composite OK且rs>0 =4", cs["ok_rs_corrected_positive_count"]==4,
        f"实测 {cs['ok_rs_corrected_positive_count']}")
    pos = [x for x in c if x["status"]=="OK" and (x.get("rs_corrected") or 0)>0]
    chk("composite 阳性组 caption_ok 全 True", all(x["caption_ok"] for x in pos),
        f"阳性组 {[(x['base_quality'],x['blocks'],x['amplitude'],x['biterr'],x['rs_corrected']) for x in pos]}")
    chk("composite 阳性组 biterr==rs_corrected (等量)", all(x["biterr"]==x["rs_corrected"] for x in pos),
        str([(x["biterr"],x["rs_corrected"]) for x in pos]))
    chk("composite 阳性 biterr 集合={1,2,3,7}",
        sorted(x["biterr"] for x in pos)==[1,2,3,7], str(sorted(x["biterr"] for x in pos)))
    chk("composite caption_ok 全 42 True", all(x["caption_ok"] for x in c),
        f"实测 {sum(1 for x in c if x['caption_ok'])}/42")

    print("\n=== B. summary 与明细复算逐项一致（容差 0）===")
    for k, v in gs.items():
        chk(f"summary.grid.{k}", s["grid"].get(k)==v, f"summary={s['grid'].get(k)!r} 复算={v!r}")
    for k, v in cs.items():
        chk(f"summary.composite.{k}", s["composite"].get(k)==v, f"summary={s['composite'].get(k)!r} 复算={v!r}")
    topmap = {
        "total_cases": "total_cases",
        "biterr_zero_count": "biterr_zero_count",
        "RS_FAIL_count": "rs_fail_count",
        "NOT_FOUND_count": "not_found_count",
        "ok_rs_corrected_positive_count": "ok_rs_corrected_positive_count",
        "min_nonzero_biterr": "min_nonzero_biterr",
        "status_distribution": "status_distribution",
    }
    for topkey, gkey in topmap.items():
        chk(f"summary 顶层.{topkey}", s.get(topkey)==gs[gkey], f"summary={s.get(topkey)!r} 复算={gs[gkey]!r}")
    chk("summary.all_branches_total_cases=562", s.get("all_branches_total_cases")==562,
        f"实测 {s.get('all_branches_total_cases')}")

    print("\n=== C. 明细完整性 / env 自证 ===")
    chk("grid index 连续 0..519", [x["index"] for x in g]==list(range(520)))
    chk("composite index 连续 0..41", [x["index"] for x in c]==list(range(42)))
    need = {"biterr","status","rs_corrected","caption_ok","jpeg_bytes","psnr_db"}
    chk("grid 每条字段齐全", all(need<=set(x.keys()) for x in g))
    chk("data_status=示例/虚构", d.get("data_status")=="示例/虚构", str(d.get("data_status")))
    srcmap = d.get("env",{}).get("source_sha256",{})
    for name, claimed in srcmap.items():
        actual = sha((ROOT/"src"/name).read_bytes())
        chk(f"env.source_sha256[{name}] 与磁盘一致", actual==claimed, f"claimed={claimed[:12]} actual={actual[:12]}")
    chk("base_png_sha256 与复跑一致", d["env"]["base_png_sha256"]=="59ecdd0e9a6d35f5f2d5f5ec06bb0ea896e349f81174905553f40203af42584c",
        d["env"]["base_png_sha256"])

    print("\n=== TOTAL ===")
    print(f"FAIL count = {len(fails)}")
    for f in fails: print("  -", f)
    return 1 if fails else 0

if __name__=="__main__":
    sys.exit(main())
