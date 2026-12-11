import base64, hashlib, re, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
viewer = os.path.join(ROOT, "viewer", "sif_viewer.html")
src = open(viewer, encoding="utf-8").read()

# 找到 ai_full: "...." 里的 base64（可能跨行，但当前是单行）
idx = src.find("ai_full:")
assert idx >= 0, "未找到 ai_full 键"
rest = src[idx + len("ai_full:"):].lstrip()
assert rest.startswith('"'), "ai_full 值不是双引号字符串"
end = rest.find('"', 1)
b64 = rest[1:end]
print("base64 len:", len(b64))

blob = base64.b64decode(b64)
print("decoded bytes:", len(blob), "sha256:", hashlib.sha256(blob).hexdigest()[:32])

disk = open(os.path.join(ROOT, "demo", "_ai_semantic", "example_semantic.sif"), "rb").read()
print("disk bytes:", len(disk), "sha256:", hashlib.sha256(disk).hexdigest()[:32])
print("BYTE_IDENTICAL:", blob == disk)

# 末尾 magic 校验
MAGIC = b"\x89SIF\r\n\x1a\n"
at = blob.rfind(MAGIC)
print("magic@:", at, "payload_len:", int.from_bytes(blob[at+8:at+12], "big"))

sys.exit(0 if blob == disk else 1)
