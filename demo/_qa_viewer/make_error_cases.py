"""Build malformed .sif fixtures independently, for C6 error-taxonomy tests.

Fixtures are written under demo/_qa_viewer/errors/ and later fed to the
viewer's *actual* decodeSIF() from the extracted HTML script.
"""
import json
import pathlib
import struct
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "demo" / "_qa_viewer" / "errors"
OUT.mkdir(parents=True, exist_ok=True)

MAGIC = b"\x89SIF\r\n\x1a\n"
sample = (ROOT / "demo" / "sample.sif").read_bytes()
base_png = (ROOT / "demo" / "base.png").read_bytes()
semantic = json.loads((ROOT / "demo" / "semantic.json").read_text(encoding="utf-8"))

# 1) NotSIF: valid PNG, no SIF trailer at all.
(OUT / "not_sif.bin").write_bytes(base_png)

# 2) Corrupt/length: payload_len declared one byte too large.
m = sample.rfind(MAGIC)
bad_len = bytearray(sample)
bad_len[m + 8:m + 12] = struct.pack(">I", struct.unpack(">I", sample[m + 8:m + 12])[0] + 1)
(OUT / "bad_len.sif").write_bytes(bad_len)

# 3) Corrupt/CRC: flip the last CRC byte; payload and JSON stay valid.
bad_crc = bytearray(sample)
bad_crc[-1] ^= 0x01
(OUT / "bad_crc.sif").write_bytes(bad_crc)

# 4) Schema: fully valid framing + CRC, but a required top-level key is removed.
broken = json.loads(json.dumps(semantic, ensure_ascii=False))
del broken["caption"]
payload = json.dumps(broken, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
(OUT / "bad_schema.sif").write_bytes(
    base_png + MAGIC + struct.pack(">I", len(payload)) + payload
    + struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF)
)

# 5) Corrupt/trailer-too-short: keep magic but truncate before 16-byte overhead.
(OUT / "short_trailer.sif").write_bytes(base_png + MAGIC + b"\x00\x00\x00\x10")

# 6) Schema/JSON parse: valid CRC over non-JSON bytes.
bad_json = b"this is definitely not json".decode().encode("utf-8")
(OUT / "bad_json.sif").write_bytes(
    base_png + MAGIC + struct.pack(">I", len(bad_json)) + bad_json
    + struct.pack(">I", zlib.crc32(bad_json) & 0xFFFFFFFF)
)

manifest = {
    fixture: {
        "bytes": len((OUT / fixture).read_bytes()),
        "sha256": __import__("hashlib").sha256((OUT / fixture).read_bytes()).hexdigest(),
    }
    for fixture in sorted(p.name for p in OUT.iterdir() if p.is_file())
}
(OUT / "fixtures.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(manifest, ensure_ascii=False, indent=2))
