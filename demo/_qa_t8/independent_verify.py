"""T8 independent verification. Read-only on deliverables; imports only the
modules under test (watermark_payload / dct_watermark) and Pillow. Never imports
make_wm_demo or selftest. Covers C2, C4, C5, C6, C7."""
import hashlib
import io
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

import watermark_payload as wp
import dct_watermark as dw
from PIL import Image

CAPTION = "一只橘猫坐在窗边，午后阳光洒进室内"

# T7 section 7.2 reference payload (data constant, not imported from selftest).
REF_HEX = (
    "A553572BED02090006E7AA97E8BEB90000000000000000000000000000000000"
    "0033E4B880E58FAAE6A998E78CABE59D90E59CA8E7AA97E8BEB9EFBC8CE58D88"
    "E5908EE998B3E58589E6B492E8BF9BE5AEA4E586850000000000000000000000"
    "00000000000000000000000000000000000000000000000000000000000000CE"
    "C1C1B50DF366269272E3E53B9FBB12F1ACACF6EF8736300CCF36FA86B1A84C3B"
    "1E0847E56C76DB73E4BC900D91C41D6ECDC22373DBB0E45C38F3DF46214EE2D4"
    "D1BC733C8F78C19ED4AC4CB7A67F571DC755960F0E5F443AA2855A5DBF8C5F92"
    "0524E4CD85A76A7CE888B3BF63C4D4D287A99A0D4415646273D42418900BCD54"
)
REF = bytes.fromhex(REF_HEX)

results = {}


def banner(tag):
    print("\n==== %s ====" % tag)


# ------------------------------------------------------------------ C2
banner("C2 baseline reconstruction (independent byte removal)")
st_b = (SRC / "selftest.py").read_bytes()
lines = st_b.splitlines(keepends=True)
i = next(k for k, ln in enumerate(lines) if b"T2-WM BEGIN" in ln)
j = next(k for k, ln in enumerate(lines) if b"T2-WM END" in ln)
st_recon = b"".join(lines[:i] + lines[j + 1:])
st_sha = hashlib.sha256(st_recon).hexdigest()
st_exp = "8ea22f47605982bfe67bf6dd7ae0812c34b220961db4da1819d294a442feed73"
labels = ["V1 往返一致".encode("utf-8"), "V2 损坏检测".encode("utf-8"),
          "V8 文档数值对齐".encode("utf-8")]
labels_ok = all(lb in st_recon for lb in labels)
print("selftest removed lines %d..%d (1-based %d..%d)" % (i, j, i + 1, j + 1))
print("selftest recon sha256 = %s" % st_sha)
print("selftest expected     = %s" % st_exp)
print("selftest MATCH = %s ; original labels preserved = %s"
      % (st_sha == st_exp, labels_ok))

cli_b = (SRC / "sif_cli.py").read_bytes()
clines = cli_b.splitlines(keepends=True)
out = []
skip = False
for ln in clines:
    if b"T2-WM-CLI BEGIN" in ln:
        skip = True
        continue
    if b"T2-WM-CLI END" in ln:
        skip = False
        continue
    if not skip:
        out.append(ln)
cli_recon = b"".join(out)
cli_sha = hashlib.sha256(cli_recon).hexdigest()
cli_exp = "39b250c41585302931f3f27646202205bb2ef02b5eb7364d725a306cbcdeea6b"
print("cli recon sha256 = %s" % cli_sha)
print("cli expected     = %s" % cli_exp)
print("cli MATCH = %s" % (cli_sha == cli_exp))
results["C2"] = {"selftest_sha": st_sha, "selftest_match": st_sha == st_exp,
                 "cli_sha": cli_sha, "cli_match": cli_sha == cli_exp,
                 "labels_ok": labels_ok}

# ------------------------------------------------------------------ C4
banner("C4 payload + soft-degrade red lines (self-built semantic dict)")
sem = {
    "caption": {"short": CAPTION, "confidence": 0.929},
    "ocr": {"texts": [{"content": "\u7a97\u8fb9", "confidence": 0.95}]},
    "objects": [
        {"category": "cat", "confidence": 0.9},
        {"category": "window", "confidence": 0.8},
    ],
}
p = wp.encode_watermark(sem)
d = wp.decode_watermark(p)
c4 = {
    "len256": len(p) == 256 == wp.WM_PAYLOAD_BYTES,
    "sentinel_a5": p[0] == 0xA5 == wp.WM_SENTINEL,
    "equals_ref_hex": p == REF,
    "status_ok": d["status"] == "OK",
    "caption_exact": bool(d["fields"] and d["fields"]["caption"]["short"] == CAPTION),
    "truncated_false": d["truncated"] is False,
}
bad = bytearray(p); bad[0] ^= 0xFF
r = wp.decode_watermark(bytes(bad))
c4["sentinel_flip_NOT_FOUND"] = (r["status"] == "NOT_FOUND" and r["fields"] is None)
bad = bytearray(p)
for k in range(64):
    bad[1 + k] ^= 0xFF
r = wp.decode_watermark(bytes(bad))
c4["inject64_RS_FAIL_fieldsNone"] = (r["fields"] is None and r["status"] == "RS_FAIL")
# high version: rebuild an RS-clean codeword carrying version=9, CRC corrected
data = bytearray(p[1:129])
data[wp.D_CTRL] = (9 << 4) | (data[wp.D_CTRL] & 0x0F)
data[wp.D_CRC:wp.D_CRC + 2] = wp.crc16_ccitt_false(bytes(data[:wp.D_CRC])).to_bytes(2, "big")
hp = bytes([0xA5]) + wp.rs_encode(bytes(data), wp.WM_RS_NSYM)
r = wp.decode_watermark(hp)
c4["high_version_reject"] = (r["status"] == "UNSUPPORTED_VERSION" and r["fields"] is None)
c4["high_version_status"] = r["status"]
# CRC fail: RS-clean codeword but corrupted CRC field
data = bytearray(p[1:129]); data[126] ^= 0x01
cp = bytes([0xA5]) + wp.rs_encode(bytes(data), wp.WM_RS_NSYM)
r = wp.decode_watermark(cp)
c4["crc_fail_fieldsNone"] = (r["status"] == "CRC_FAIL" and r["fields"] is None)
c4["crc_fail_status"] = r["status"]
for k, v in c4.items():
    print("%-28s %s" % (k, v))
results["C4"] = c4

# ------------------------------------------------------------------ C5
banner("C5 CRC vector + RS injection (independent RNG)")
c5 = {"crc_check_29B1": wp.crc16_ccitt_false(b"123456789") == 0x29B1}
codeword = p[1:]
rng = random.Random(44771103)  # my own seed, not selftest's 20261210
c5["recovery"] = {}
for nerr in (16, 32, 48, 63):
    good = 0
    for _ in range(12):
        t = list(codeword)
        for pos in rng.sample(range(255), nerr):
            t[pos] ^= rng.randrange(1, 256)
        fixed, _ = wp.rs_decode(t)
        good += 1 if fixed == list(codeword) else 0
    c5["recovery"][nerr] = good
    print("inject %2d bytes -> recovered %2d/12" % (nerr, good))
rej = 0
for _ in range(12):
    t = list(codeword)
    for pos in rng.sample(range(255), 64):
        t[pos] ^= rng.randrange(1, 256)
    fixed, _ = wp.rs_decode(t)
    rej += 1 if fixed is None else 0
c5["reject64"] = rej
print("inject 64 bytes -> correctly rejected %2d/12" % rej)
print("CRC check 0x29B1 =", c5["crc_check_29B1"])
results["C5"] = c5

# ------------------------------------------------------------------ evaluation helper
def evaluate(label, px):
    ext = dw.extract_watermark(px)
    res = wp.decode_watermark(ext)
    berr = dw.bit_error_count(REF, ext)
    sentinel_ok = ext[0] == 0xA5
    rs = res["fields"]["rs_corrected_symbols"] if res["fields"] else None
    cap = res["fields"]["caption"]["short"] if res["fields"] else None
    cap_ok = (cap == CAPTION)
    trigger = (berr > 0 and (rs or 0) > 0 and cap_ok)
    row = {"label": label, "status": res["status"], "biterr": berr,
           "rs_corrected": rs, "sentinel_ok": sentinel_ok,
           "caption_ok": cap_ok, "trigger": trigger}
    print("%-22s status=%-20s biterr=%4d rs=%-4s sent=%-5s cap=%-5s TRIGGER=%s"
          % (label, res["status"], berr, rs, sentinel_ok, cap_ok, trigger))
    return row

# ------------------------------------------------------------------ C6
banner("C6 real JPEG round trip (re-encode watermarked.png with Pillow)")
with Image.open(ROOT / "demo" / "watermarked.png") as im:
    jsrc = im.convert("RGB")
c6 = []
for q in (75, 50, 40, 30):
    buf = io.BytesIO()
    jsrc.save(buf, format="JPEG", quality=q)
    buf.seek(0)
    with Image.open(buf) as im:
        px = im.convert("RGB").tobytes()
    c6.append(evaluate("JPEG q%d" % q, px))
results["C6"] = c6

# ------------------------------------------------------------------ C7
banner("C7 DISTINGUISHING experiment: does RS fire under REAL perturbations?")
c7 = {"jpeg_gradient": [], "gauss_noise": [], "brightness": [], "block_perturb": []}
with Image.open(ROOT / "demo" / "watermarked.png") as im:
    base_px = im.convert("RGB").tobytes()

print("-- JPEG quality gradient --")
for q in (95, 90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 40, 35, 30, 25, 20, 15, 10):
    buf = io.BytesIO()
    jsrc.save(buf, format="JPEG", quality=q)
    buf.seek(0)
    with Image.open(buf) as im:
        px = im.convert("RGB").tobytes()
    c7["jpeg_gradient"].append(evaluate("JPEG q%d" % q, px))

print("-- Gaussian noise on RGB --")
for sigma in (2, 3, 4, 5, 6, 8, 12):
    rng = random.Random(9000 + sigma)
    arr = bytearray(base_px)
    for k in range(len(arr)):
        v = rng.gauss(0, sigma)
        arr[k] = 0 if arr[k] + v < 0 else (255 if arr[k] + v > 255 else int(arr[k] + v))
    c7["gauss_noise"].append(evaluate("gauss sigma%d" % sigma, bytes(arr)))

print("-- Brightness shift (equal RGB) --")
for delta in (-3, -2, -1, 1, 2, 3):
    arr = bytearray(base_px)
    for k in range(len(arr)):
        arr[k] = 0 if arr[k] + delta < 0 else (255 if arr[k] + delta > 255 else arr[k] + delta)
    c7["brightness"].append(evaluate("bright %+d" % delta, bytes(arr)))

print("-- Directed block perturbation on NON-sentinel blocks (>=16) --")
for nblocks in (2, 5, 10, 20, 40, 80):
    for amp in (12, 24, 40):
        rng = random.Random(nblocks * 1000 + amp)
        arr = bytearray(base_px)
        for b in range(16, 16 + nblocks):
            bx = b % 64
            by = b // 64
            for yy in range(8):
                for xx in range(8):
                    idx = ((by * 8 + yy) * 512 + bx * 8 + xx) * 3
                    v = rng.randint(-amp, amp)
                    for c in range(3):
                        nv = arr[idx + c] + v
                        arr[idx + c] = 0 if nv < 0 else (255 if nv > 255 else nv)
        c7["block_perturb"].append(evaluate("blk%d amp%d" % (nblocks, amp), bytes(arr)))

trigger_rows = [r for grp in c7.values() for r in grp if r["trigger"]]
c7["any_trigger"] = len(trigger_rows) > 0
c7["trigger_count"] = len(trigger_rows)
c7["trigger_samples"] = trigger_rows[:10]
results["C7"] = c7
print("\nC7 ANY REAL-PERTURBATION RS TRIGGER = %s (count=%d)"
      % (c7["any_trigger"], c7["trigger_count"]))

out_path = Path(__file__).resolve().parent / "independent_results.json"
out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n[written] %s" % out_path)
