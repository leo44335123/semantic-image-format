"""QA-T15 independent static checks (C3/C4/C10/C11 static).

Reads the delivered HTML from disk, extracts its <script> block, verifies all
DOM ids referenced by $("...") actually exist, and counts network/API markers.
Writes sif_viewer_extract.js + c_static_scan.json. Nothing here trusts the
implementer's self-report.
"""
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "demo" / "_qa_viewer"
HTML = ROOT / "viewer" / "sif_viewer.html"

html = HTML.read_text(encoding="utf-8")
scripts = re.findall(r"<script(?:\s[^>]*)?>([\s\S]*?)</script>", html)
assert len(scripts) == 1, f"expected exactly 1 <script>, got {len(scripts)}"
js = scripts[0]
(OUT / "sif_viewer_extract.js").write_text(js, encoding="utf-8")

# C10: markers that would imply network / external code / API calls.
patterns = {
    "fetch_call": r"\bfetch\s*\(",
    "XMLHttpRequest": r"\bXMLHttpRequest\b",
    "import_statement": r"\bimport\s",
    "http_url": r"https?://",
    "script_src": r"<script[^>]*\bsrc\s*=",
    "link_href": r"<link[^>]*\bhref\s*=",
    "module_type": r"type\s*=\s*[\"']module[\"']",
    "websocket": r"\bWebSocket\b",
    "sendBeacon": r"\bsendBeacon\b",
    "ajax": r"\bXMLHttpRequest|\bajax\b",
}
scan = {}
for name, pat in patterns.items():
    hits = [(i + 1, line.strip()[:160]) for i, line in enumerate(html.splitlines()) if re.search(pat, line)]
    scan[name] = {"count": len(hits), "hits": hits[:10]}

# C10: every $("id") reference must resolve to an id present in the HTML.
declared_ids = set(re.findall(r"\bid\s*=\s*[\"']([^\"']+)[\"']", html))
referenced_ids = set(re.findall(r"\$\(\s*[\"']([^\"']+)[\"']\s*\)", js))
missing_ids = sorted(referenced_ids - declared_ids)

# C4 (static half): embedded base64 vs disk bytes.
b64s = re.findall(r'^\s*(sample(?:_ai)?)\s*:\s*"([A-Za-z0-9+/=]+)"', js, re.M)
embedded = dict(b64s)
base64_checks = {}
for key, disk in (("sample", "demo/sample.sif"), ("sample_ai", "demo/sample_ai.sif")):
    disk_bytes = (ROOT / disk).read_bytes()
    emb_bytes = __import__("base64").b64decode(embedded.get(key, ""))
    base64_checks[key] = {
        "embedded_len": len(emb_bytes),
        "disk_len": len(disk_bytes),
        "byte_equal": emb_bytes == disk_bytes,
        "embedded_sha256": hashlib.sha256(emb_bytes).hexdigest(),
        "disk_sha256": hashlib.sha256(disk_bytes).hexdigest(),
    }

result = {
    "script_count": len(scripts),
    "extracted_bytes": len(js.encode("utf-8")),
    "extracted_sha256": hashlib.sha256(js.encode("utf-8")).hexdigest(),
    "network_scan": scan,
    "declared_id_count": len(declared_ids),
    "referenced_id_count": len(referenced_ids),
    "missing_ids": missing_ids,
    "base64_checks": base64_checks,
}
(OUT / "c_static_scan.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps(result, ensure_ascii=False, indent=2))

# C3: node --check on the extracted script.
node = subprocess.run(["node", "--check", str(OUT / "sif_viewer_extract.js")],
                      capture_output=True, text=True)
print(f"NODE_CHECK_EXIT={node.returncode}")
if node.stdout:
    print(node.stdout)
if node.stderr:
    print(node.stderr, file=sys.stderr)
result["node_check_exit"] = node.returncode
(OUT / "c_static_scan.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
)
sys.exit(node.returncode)
