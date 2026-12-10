"""C12 second half: verify T14's R1-R8 requirement->implementation claims resolve."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "demo" / "_qa_viewer"
html = (ROOT / "viewer" / "sif_viewer.html").read_text(encoding="utf-8")
js = (OUT / "sif_viewer_extract.js").read_text(encoding="utf-8")
spec = (ROOT / "data" / "T14_SIF查看器规范.md").read_text(encoding="utf-8")

requirements = {
    "R1": ["id=\"fileInput\"", "id=\"dropZone\"", "readAsArrayBuffer", "dragover", "drop"],
    "R2": ["function decodeSIF", "function crc32", "function validateSemantic", "NotSIFError", "CorruptSIFError", "SchemaError", "function showError"],
    "R3": ["function detectMime", "createObjectURL", "new Blob", "id=\"previewImg\""],
    "R4": ["function renderBboxes", "coords_norm", "coords_px", "id=\"bboxToggle\"", "id=\"bboxCount\"", "function renderObjectList", "function renderOcrList"],
    "R5": ["id=\"secCaption\"", "id=\"secProvenance\"", "id=\"secImageRef\"", "id=\"secVisualStyle\"", "id=\"secRelations\"", "id=\"secDepth\"", "id=\"secExtensions\"", "id=\"secAI\""],
    "R6": ["function renderAI", "x_ai_encoding", "generation_intent", "decode_profile", "data_status", "软降级"],
    "R7": ["var INTENT_RULES", "function classifyIntent", "function sliceSemantic", "function renderFastResult", "未调用任何 API", "token 非真实计数"],
    "R8": ["var DEMOS", "function loadDemo", "id=\"demoBtn\"", "id=\"demoAiBtn\"", "id=\"rawJson\"", "function copyRaw"],
}
rows = []
for rid, markers in requirements.items():
    missing = [m for m in markers if m not in html and m not in js]
    rows.append({"id": rid, "markers": len(markers), "missing": missing, "pass": not missing})

result = {
    "t14_requirement_rows": sorted(set(re.findall(r"\|\s*(R\d+)\s*\|", spec))),
    "mapping_checks": rows,
    "all_pass": all(r["pass"] for r in rows),
}
(OUT / "c12_mapping.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["all_pass"] else 1)
