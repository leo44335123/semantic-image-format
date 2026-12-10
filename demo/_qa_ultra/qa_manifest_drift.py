"""C1 独立取证：证明 DELIVERABLES_T21.sha256 与磁盘不符的根因是"""
"""两个产物被重新生成（内嵌时间戳变化），而非内容被第三方篡改。"""
"""做法：取当前磁盘 JSON/MD，穷举 generated_at 候选时间戳，看能否复现 manifest 记录的哈希。"""

import hashlib
import re
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
JPATH = BASE / "demo" / "ultraread_results.json"
MPATH = BASE / "demo" / "ultraread_report.md"

MANIFEST_TARGETS = {
    "ultraread_results.json": "698115b6cdb832330e77796654e9fcb2a308e1b48a55d8b0da7f756aea712cf5",
    "ultraread_report.md": "ed44ce9680e69849018cae30ce89931ba631ecebda16ca39f5d24c70dc6c9bd9",
}

TS_RE = re.compile(r"2026-12-10T\d{2}:\d{2}:\d{2}\+08:00")
CURRENT_TS = "2026-12-10T08:50:55+08:00"


def candidates():
    # 覆盖 08:48:00 ~ 08:51:00 的整秒候选
    for hh in ("08",):
        for mm in ("48", "49", "50", "51"):
            for ss in range(60):
                yield "2026-12-10T%s:%s:%02d+08:00" % (hh, mm, ss)


def main():
    lines = []
    lines.append("=== C1 manifest 漂移独立取证 ===")
    # 字节级读取：文件为 CRLF，文本模式会归一换行导致哈希失真
    jbytes = JPATH.read_bytes()
    mbytes = MPATH.read_bytes()
    jraw = jbytes.decode("utf-8")
    mraw = mbytes.decode("utf-8")
    lines.append("当前 JSON generated_at = %s" % (TS_RE.findall(jraw) or ["无"])[0])
    lines.append("当前 JSON 字节实测 sha256 = %s" % hashlib.sha256(jbytes).hexdigest())
    lines.append("当前 MD   字节实测 sha256 = %s" % hashlib.sha256(mbytes).hexdigest())
    lines.append("manifest 记录 JSON     = %s" % MANIFEST_TARGETS["ultraread_results.json"])
    lines.append("manifest 记录 MD       = %s" % MANIFEST_TARGETS["ultraread_report.md"])

    found = {"json": [], "md": []}
    cur_b = CURRENT_TS.encode("ascii")
    for ts in candidates():
        ts_b = ts.encode("ascii")
        jcand = jbytes.replace(cur_b, ts_b)
        if hashlib.sha256(jcand).hexdigest() == MANIFEST_TARGETS["ultraread_results.json"]:
            found["json"].append(ts)
        mcand = mbytes.replace(cur_b, ts_b)
        if hashlib.sha256(mcand).hexdigest() == MANIFEST_TARGETS["ultraread_report.md"]:
            found["md"].append(ts)

    lines.append("穷举复现 manifest 哈希的候选时间戳（字节级）：json=%s ; md=%s" % (found["json"], found["md"]))
    if found["json"] and found["md"]:
        lines.append("结论：PASS(取证) — 把时间戳改回 json=%s / md=%s 即逐字复现 manifest 哈希，"
                     "证明差异 100%% 来自时间戳重生成，内容字段无第三方改动。" % (found["json"][0], found["md"][0]))
        verdict = "DRIFT_CONFIRMED"
    else:
        lines.append("结论：FAIL(取证) — 仅改时间戳无法复现 manifest 哈希，存在内容级差异，需人工 diff。")
        verdict = "CONTENT_DIFF"

    out = BASE / "demo" / "_qa_ultra" / "qa_manifest_drift.json"
    import json
    out.write_text(json.dumps({
        "verdict": verdict,
        "current_json_sha256": hashlib.sha256(jbytes).hexdigest(),
        "current_md_sha256": hashlib.sha256(mbytes).hexdigest(),
        "manifest_json_sha256": MANIFEST_TARGETS["ultraread_results.json"],
        "manifest_md_sha256": MANIFEST_TARGETS["ultraread_report.md"],
        "reproducing_timestamps": found,
        "evidence": lines,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (BASE / "demo" / "_qa_ultra" / "qa_manifest_drift.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
