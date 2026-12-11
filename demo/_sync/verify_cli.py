#!/usr/bin/env python3
"""T48 零依赖证据校验：只读取 demo/_sync/ 下真实 CLI 产物，逐项断言。

用法：python demo/_sync/verify_cli.py
退出码：全部 PASS -> 0；任一 FAIL -> 1。
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEMO = HERE.parent
passed = 0
failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS  {name}")
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def text(name):
    return (HERE / name).read_text(encoding="utf-8")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---- 0. 文件齐备 ----
required = [
    "baseline_semantic_no_sha.json", "new_semantic.json", "old_no_sha.sif",
    "report_match.json", "report_mismatch.json", "report_unknown.json",
    "report_after_update.json", "synced.sif", "decoded_semantic.json",
    "rejections.txt", "test_results.txt", "cli_roundtrip.json",
]
for name in required:
    check(f"文件存在 {name}", (HERE / name).is_file())

base = DEMO / "base.png"
changed = DEMO / "base512.png"
base_sha = sha(base)
changed_sha = sha(changed)

# ---- 1. sync-check 三态报告 ----
match = load("report_match.json")
mismatch = load("report_mismatch.json")
unknown = load("report_unknown.json")
after = load("report_after_update.json")

check("report_match status=match", match["status"] == "match", match["status"])
check("report_mismatch status=mismatch", mismatch["status"] == "mismatch", mismatch["status"])
check("report_unknown status=unknown", unknown["status"] == "unknown", unknown["status"])
check("report_after_update status=match", after["status"] == "match", after["status"])

for label, report in [("match", match), ("mismatch", mismatch), ("unknown", unknown)]:
    for key in ["status", "old", "new", "checks", "notice", "data_status"]:
        check(f"report_{label} 含 {key}", key in report)
    for key in ["sha256", "width", "height", "format"]:
        check(f"report_{label}.old 含 {key}", key in report["old"])
    for key in ["sha256", "width", "height", "format", "size_bytes"]:
        check(f"report_{label}.new 含 {key}", key in report["new"])
    for key in ["sha256_match", "dimension_match", "size_match"]:
        check(f"report_{label}.checks 含 {key}", key in report["checks"])
    check(
        f"report_{label} notice 口径",
        "不推断图片内容语义" in report["notice"]
        and "重新识别后重封装" in report["notice"],
    )
    check(f"report_{label} 未伪造 data_status", report["data_status"] == "unknown")

check("match.new.sha256 实测一致", match["new"]["sha256"] == base_sha)
check("match.new.size_bytes 实测一致", match["new"]["size_bytes"] == base.stat().st_size)
check("match.checks 双 true", match["checks"]["sha256_match"] is True and match["checks"]["dimension_match"] is True)
check("size_match 恒 Null（schema 无旧 size_bytes）", match["checks"]["size_match"] is None)
check("mismatch.new.sha256 实测一致", mismatch["new"]["sha256"] == changed_sha)
check("mismatch.checks 双 false", mismatch["checks"]["sha256_match"] is False and mismatch["checks"]["dimension_match"] is False)
check("unknown.old.sha256 为 Null", unknown["old"]["sha256"] is None)
check("unknown.checks.sha256_match 为 Null", unknown["checks"]["sha256_match"] is None)
check("unknown 尺寸仍客观比对", unknown["checks"]["dimension_match"] is True)
check("recheck 同步后 sha 一致", after["new"]["sha256"] == changed_sha)

# ---- 2. sync-update 产物 ----
sif = (HERE / "synced.sif").read_bytes()
check("synced.sif magic=895349460D0A1A0A", sif[changed.stat().st_size:][:8] == b"\x89SIF\r\n\x1a\n")
semantic = load("decoded_semantic.json")
original = load("new_semantic.json")

check("schema_version 库覆盖为 1.0.0", semantic["schema_version"] == "1.0.0")
ir = semantic["image_ref"]
check("image_ref.width 实测覆盖", ir["width"] == 512 and ir["width"] != original["image_ref"]["width"])
check("image_ref.height 实测覆盖", ir["height"] == 512)
check("image_ref.format 实测覆盖", ir["format"] == "png")
check("image_ref.sha256 实测覆盖", ir["sha256"] == changed_sha and ir["sha256"] != original["image_ref"]["sha256"])
check("image_ref.uri 未传则缺席", "uri" not in ir)
prov = semantic["provenance"]
check("provenance.pipeline_name=sif-sync", prov["pipeline_name"] == "sif-sync")
check("provenance.recognition_time 含 T 与时区", "T" in prov["recognition_time"] and "+" in prov["recognition_time"])
check("provenance.models 单条 classification", len(prov["models"]) == 1 and prov["models"][0]["task"] == "classification")
check("caption 原文逐字段保留", semantic["caption"] == original["caption"])
check("objects 原文逐字段保留", semantic["objects"] == original["objects"])
check("顶层未知字段 semantic_id 共存", semantic["semantic_id"] == "keep-verbatim")

xsync = semantic["extensions"]["x_sync"]
for key in [
    "version", "sync_type", "old_sha256", "new_sha256", "synced_image_ref",
    "model_redetect_required", "semantic_source", "data_status", "note", "generator",
]:
    check(f"x_sync 含 {key}", key in xsync)
check("x_sync.version", xsync["version"] == "1.0.0")
check("x_sync.sync_type=content_change", xsync["sync_type"] == "content_change")
check("x_sync.old_sha256 取自旧声明", xsync["old_sha256"] == match["old"]["sha256"])
check("x_sync.new_sha256 实测", xsync["new_sha256"] == changed_sha)
check("x_sync.model_redetect_required=true", xsync["model_redetect_required"] is True)
check("x_sync.semantic_source=model_self_report", xsync["semantic_source"] == "model_self_report")
check("x_sync.data_status=real", xsync["data_status"] == "real")
check("x_sync.generator", xsync["generator"] == "sif-core::sync_update")
check("x_sync.note 如实写入", xsync["note"] == "内容改动后模型重新识别")
for key in ["width", "height", "format", "sha256"]:
    check(f"x_sync.synced_image_ref 含 {key}", key in xsync["synced_image_ref"])

ext = semantic["extensions"]
check("其余扩展 x_keep_me 共存不覆盖", ext["x_keep_me"] == original["extensions"]["x_keep_me"])
check("其余扩展 x_object_parts 共存不覆盖", ext["x_object_parts"] == original["extensions"]["x_object_parts"])
ai = ext["x_ai_encoding"]
check("x_ai_encoding.custom 共存不覆盖", ai["custom"] == "stay")
notice = ai.get("semantic_source_notice", "")
check("notice 含自报/非检测/不得作证据", all(k in notice for k in ["模型重新识别自报", "非视觉检测结果", "不得作识别证据"]))
check("不伪造 x_ai_encoding.data_status", "data_status" not in ai)
ops = ext["x_image_ops"]
check("x_image_ops 单条（last）", isinstance(ops, list) and len(ops) == 1)
check("history op=content_change", ops[0]["op"] == "content_change")
check("history generator", ops[0]["generator"] == "sif-core::sync_update")
check("history 含 old_*/new_*/synced_image_ref", all(k in ops[0] for k in ["old_width", "old_height", "old_sha256", "new_width", "new_height", "new_sha256", "synced_image_ref"]))

# ---- 3. 非法输入拒绝记录 ----
rej = text("rejections.txt")
check("拒绝记录 4 组", rej.count("exit=1") == 4, f"exit=1 计数={rej.count('exit=1')}")
check("拒绝记录全部未落盘", rej.count("PASS：未落盘") == 4)
check("拒绝记录含 data_status 口径", "data_status 缺失或非法" in rej)
check("拒绝记录含非图片口径", "new_image 不是可解析图片" in rej)

# ---- 4. 全量测试与轮次摘要 ----
results = text("test_results.txt")
passed_counts = [int(n) for n in re.findall(r"test result: ok\. (\d+) passed", results)]
check("全量测试无 failed", "0 failed" in results)
check("全量测试合计 101 passed", sum(passed_counts) == 101, f"sum={sum(passed_counts)}")
check("T48 专项 10/10", "10 passed" in results)
roundtrip = load("cli_roundtrip.json")
check("cli_roundtrip 记录真实时间", roundtrip.get("generation_time") == prov["recognition_time"])
check("cli_roundtrip 记录三态", roundtrip.get("sync_check_status") == ["match", "mismatch", "unknown"])
check("cli_roundtrip 记录 sha", roundtrip.get("new_sha256") == changed_sha)

print(f"\nT48 CLI 证据校验：{passed} PASS / {failed} FAIL")
sys.exit(0 if failed == 0 else 1)
