"""T8 C8 (blind payload read via real CLI wm_extract output) + C9 (doc/code
literal consistency). Read-only on deliverables."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

C8_OUT = Path(__file__).resolve().parent / "wm_extract_cli_blind.json"

# --- run the REAL CLI wm_extract against the real watermarked image ---
cmd = [sys.executable, str(SRC / "sif_cli.py"), "wm_extract",
       "--image", str(ROOT / "demo" / "watermarked.png"),
       "--out-semantic", str(C8_OUT)]
proc = subprocess.run(cmd, capture_output=True, text=True)
print("CLI wm_extract rc=%d stdout=%s" % (proc.returncode, proc.stdout.strip()))

# C8 BLIND: only read the emitted JSON, never semantic.json
rep = json.loads(C8_OUT.read_text(encoding="utf-8"))
f = rep["fields"]
print("\n==== C8 blind Q&A from wm_extract JSON only ====")
print("Q1 图里有什么 -> objects categories =", [o["category"] for o in f["objects"]],
      " / category_zh =", [o["category_zh"] for o in f["objects"]])
print("Q1 caption     ->", f["caption"]["short"])
print("Q2 图中文字    ->", [t["content"] for t in f["ocr"]["texts"]])
print("data_status    ->", rep["data_status"])
print("truncated      ->", rep["truncated"])
print("status         ->", rep["status"])

import watermark_payload as wp
c8 = {
    "cli_rc0": proc.returncode == 0,
    "answers_what": any(o["category"] in ("cat", "window") for o in f["objects"]),
    "answers_text": any(t["content"] == "\u7a97\u8fb9" for t in f["ocr"]["texts"]),
    "data_status_marked": "\u793a\u4f8b/\u865a\u6784" in rep["data_status"],
    "truncated_false": rep["truncated"] is False,
    "status_ok": rep["status"] == "OK",
    "objects_match_classtable": all(
        o["category"] == wp.CLASS_TABLE.get(o["id"], (None, None))[1]
        for o in f["objects"]
    ),
}
print("\nC8 checks:")
for k, v in c8.items():
    print("  %-28s %s" % (k, v))

# --- C9 doc/code literal consistency, read literal values from source ---
print("\n==== C9 doc/code literal consistency ====")
appendix = (ROOT / "data" / "\u6c34\u5370\u5c42\u589e\u91cf\u9644\u5f55.md").read_text(encoding="utf-8")
code_values = {
    "WM_SENTINEL": hex(wp.WM_SENTINEL),
    "WM_PAYLOAD_BYTES": str(wp.WM_PAYLOAD_BYTES),
    "WM_RS_N": str(wp.WM_RS_N),
    "WM_RS_K": str(wp.WM_RS_K),
    "WM_RS_T": str(wp.WM_RS_T),
    "WM_GF_PRIM": hex(wp.WM_GF_PRIM),
    "WM_CRC_POLY": hex(wp.WM_CRC_POLY),
    "WM_VERSION": str(wp.WM_VERSION),
    "D_CTRL": str(wp.D_CTRL),
    "D_CRC": str(wp.D_CRC),
}
import dct_watermark as dw
code_values["BLOCK"] = str(dw.BLOCK)
code_values["TOTAL_BLOCKS"] = str(dw.TOTAL_BLOCKS)
code_values["PAYLOAD_BITS"] = str(dw.PAYLOAD_BITS)
code_values["DEFAULT_STRENGTH"] = str(dw.DEFAULT_STRENGTH)
for k, v in code_values.items():
    print("  %-20s code=%s in_doc=%s" % (k, v, v in appendix))

# command names appear in CLI source and in appendix
cli_src = (SRC / "sif_cli.py").read_text(encoding="utf-8")
cmd_checks = {}
for name in ("wm_embed", "wm_extract"):
    cmd_checks[name] = {
        "in_cli": ('"%s"' % name) in cli_src,
        "in_doc": name in appendix,
    }
    print("  cmd %-10s in_cli=%s in_doc=%s" % (name, cmd_checks[name]["in_cli"], cmd_checks[name]["in_doc"]))

# specific literal fragments the task requires
frag = {
    "sentinel_0xA5": "0xA5" in appendix,
    "RS(255,128)": "255" in appendix and "128" in appendix,
    "t=63": "63" in appendix,
    "GF_0x11D": "0x11D" in appendix,
    "baseline_selftest_sha": "8ea22f47605982bfe67bf6dd7ae0812c34b220961db4da1819d294a442feed73" in appendix,
    "baseline_cli_sha": "39b250c41585302931f3f27646202205bb2ef02b5eb7364d725a306cbcdeea6b" in appendix,
}
print("\nC9 required literal fragments:")
for k, v in frag.items():
    print("  %-26s %s" % (k, v))

# C10 skill-forge 7 triggers - judgement recorded in report, just echo checklist
print("\n==== C10 skill-forge 7 triggers (for report) ====")
triggers = [
    "1 same workflow in >=2 tasks",
    "2 defect=spec-gap/misunderstanding (not oneoff)",
    "3 user explicit 'make it a skill'",
    "4 user corrected a member behavior",
    "5 external tool/API changed, old skill invalid",
    "6 retro: strength>=2 projects zero-rework / defect>=2 projects",
    "7 subsession routing mismatch",
]
for t in triggers:
    print("  -", t)
