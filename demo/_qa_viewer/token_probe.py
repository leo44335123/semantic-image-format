"""One-off diagnostic: locate any serialization difference not covered by 0.0->0."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import fast_read  # noqa: E402

OUT = ROOT / "demo" / "_qa_viewer"
j = json.loads((OUT / "js_intents.json").read_text(encoding="utf-8"))
q = "一个完全无关的问题xyz123"
sem = json.loads((ROOT / "demo" / "semantic.json").read_text(encoding="utf-8"))
py = fast_read.slice_semantic(sem, fast_read.classify_intent(q), 0.7)
p = json.dumps(py["fields"], ensure_ascii=False, separators=(",", ":"))
t = j["results"]["sample"][q]["_js_fields_json"]
c = re.sub(r"(?<![\d.])(\d+)\.0(?=\D|$)", r"\1", p)
print("lengths py/js/converted:", len(p), len(t), len(c))
i = 0
while i < min(len(c), len(t)) and c[i] == t[i]:
    i += 1
print("first converted-vs-js diff at", i)
print("CONVERTED:", repr(c[max(0, i - 60):i + 100]))
print("JS       :", repr(t[max(0, i - 60):i + 100]))
for m in re.finditer(r"[0-9]+\.[0-9]+", p):
    print("py float token:", m.group(0), "at", m.start())
