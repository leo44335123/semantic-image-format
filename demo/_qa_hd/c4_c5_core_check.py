# -*- coding: utf-8 -*-
"""C4/C5: core decode of HD sample + independent derivation check against 64x64 base.

No implementation script is imported: the expected HD semantic is rebuilt here from
demo/semantic.json with an independent recursive rule, then deep-compared to disk.
"""
from __future__ import annotations

import copy
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from sif_core import MAGIC, decode_bytes, validate_semantic  # noqa: E402

QA = ROOT / "demo" / "_qa_hd"
BASE = ROOT / "demo" / "semantic.json"
HDJSON = ROOT / "demo" / "semantic_hd.json"
SIF = ROOT / "demo" / "sample_hd.sif"
IMG64 = ROOT / "demo" / "base.png"
IMG512 = ROOT / "demo" / "base512.png"
OUT = QA / "logs" / "c4_c5.json"


def walk_px(obj):
    """Return (path, old, new) for every coords_px leaf, independently."""
    found = []

    def rec(v, path):
        if isinstance(v, dict):
            for k, val in v.items():
                rec(val, path + [str(k)])
        elif isinstance(v, list):
            if path and path[-1] == "coords_px":
                found.append(("/".join(path), list(v), [round(float(x) * 8) for x in v]))
            else:
                for i, val in enumerate(v):
                    rec(val, path + [str(i)])

    rec(obj, [])
    return found


def diff_paths(a, b, path="$", out=None, cap=40):
    if out is None:
        out = []
    if len(out) >= cap:
        return out
    if type(a) is not type(b):
        out.append(f"{path}: type {type(a).__name__} != {type(b).__name__}")
        return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}.{k}: missing in base-derived")
            elif k not in b:
                out.append(f"{path}.{k}: missing in HD")
            else:
                diff_paths(a[k], b[k], f"{path}.{k}", out, cap)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"{path}: len {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff_paths(x, y, f"{path}[{i}]", out, cap)
    elif a != b:
        out.append(f"{path}: {a!r} != {b!r}")
    return out


def main() -> int:
    sif = SIF.read_bytes()
    img512 = IMG512.read_bytes()
    img64 = IMG64.read_bytes()
    base = json.loads(BASE.read_text(encoding="utf-8"))
    hd_disk = json.loads(HDJSON.read_text(encoding="utf-8"))

    img, sem = decode_bytes(sif)
    magic_at = sif.rfind(MAGIC)
    payload_len = struct.unpack(">I", sif[magic_at + 8:magic_at + 12])[0]
    crc_stored = struct.unpack(">I", sif[magic_at + 12 + payload_len:magic_at + 16 + payload_len])[0]
    checks = {}
    checks["decode_image_equals_base512"] = (img == img512)
    checks["decode_semantic_deep_equals_hd_json"] = (sem == hd_disk)
    checks["validate_semantic_empty"] = (validate_semantic(sem) == [])
    checks["image_ref_512"] = (sem["image_ref"]["width"] == 512 and sem["image_ref"]["height"] == 512)
    checks["image_ref_sha_matches_disk"] = (
        sem["image_ref"]["sha256"] == hashlib.sha256(img512).hexdigest()
    )
    checks["trailer_layout"] = (
        magic_at == len(img512)
        and payload_len == len(sif) - len(img512) - 16
        and sif[magic_at:magic_at + 8] == MAGIC
    )
    print("C4", json.dumps(checks, ensure_ascii=False))

    # Independent derivation from 64x64 semantics.
    expected = copy.deepcopy(base)
    expected["image_ref"].update({
        "width": 512,
        "height": 512,
        "sha256": hashlib.sha256(img512).hexdigest(),
        "uri": "demo/base512.png",
    })
    px_pairs = walk_px(expected)
    notice = hd_disk.get("extensions", {}).get("x_hd_notice")
    notice_ok = (
        isinstance(notice, dict)
        and notice.get("data_status") == "示例/虚构"
        and notice.get("derived_from") == "demo/semantic.json"
    )
    checks["x_hd_notice_ok"] = notice_ok
    px_numbers = sum(len(v) for _, v, _ in px_pairs)
    print(f"coords_px_arrays={len(px_pairs)} (require 5) coords_px_numbers={px_numbers} (require 20)")
    for p, old, new in px_pairs:
        # write back independently derived value
        node = expected
        parts = p.split("/")
        for k in parts[:-1]:
            node = node[int(k)] if k.isdigit() else node[k]
        node[parts[-1]] = new
    if notice_ok:
        expected.setdefault("extensions", {})["x_hd_notice"] = notice
    diffs = diff_paths(expected, hd_disk)
    checks["derived_deep_equal"] = (not diffs and len(px_pairs) == 5 and px_numbers == 20)
    checks["x_demo_notice_unchanged"] = (
        base.get("extensions", {}).get("x_demo_notice")
        == hd_disk.get("extensions", {}).get("x_demo_notice")
    )
    print("C5_diff_paths=" + json.dumps(diffs[:10], ensure_ascii=False))

    # NEAREST 8x downsample must be pixel-identical to the 64x64 base.
    pixel_equal = None
    try:
        from PIL import Image
        import io
        a = Image.open(io.BytesIO(img64)).convert("RGBA")
        b = Image.open(io.BytesIO(img512)).convert("RGBA")
        pixel_equal = (b.resize((64, 64), Image.NEAREST).tobytes() == a.tobytes())
        print(f"PIL_nearest_downsample_identical={pixel_equal} sizes={a.size}->{b.size}")
    except Exception as exc:  # pragma: no cover
        print(f"PIL_check_unavailable: {exc!r}")

    all_ok = all(checks.values()) and pixel_equal is True
    OUT.write_text(json.dumps({
        "checks": checks,
        "diff_paths": diffs[:40],
        "coords_px_arrays": len(px_pairs),
        "coords_px_numbers": px_numbers,
        "coords_px_sample": px_pairs[:5],
        "pil_nearest_identical": pixel_equal,
        "sif_sha256": hashlib.sha256(sif).hexdigest(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("C4_C5_EXIT=" + ("0" if all_ok else "1"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
