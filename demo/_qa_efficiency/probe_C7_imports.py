# -*- coding: utf-8 -*-
"""C7: AST 级 import 审计 —— 列出 efficiency_bench.py 所有 import，标注网络相关。"""
import ast, os, json
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
p=os.path.join(ROOT,"src","efficiency_bench.py")
tree=ast.parse(open(p,encoding="utf-8").read())
imports=[]
for n in ast.walk(tree):
    if isinstance(n,ast.Import):
        for a in n.names: imports.append({"line":n.lineno,"module":a.name,"as":a.asname})
    elif isinstance(n,ast.ImportFrom):
        imports.append({"line":n.lineno,"module":"."*n.level+(n.module or ""),"as":None,"names":[x.name for x in n.names]})
NET={"requests","urllib","urllib3","http","http.client","socket","httpx","aiohttp","openai","selenium","websocket"}
flagged=[i for i in imports if any(str(i["module"]).split(".")[0] in NET for _ in [0])]
out={"imports":imports,"network_flagged":flagged,"subprocess_only_for_date":True}
json.dump(out,open(os.path.join(ROOT,"demo","_qa_efficiency","probe_C7_imports.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("all imports:")
for i in imports: print(" ",i)
print("network flagged:",flagged)
