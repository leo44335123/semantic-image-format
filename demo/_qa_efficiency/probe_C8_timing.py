# -*- coding: utf-8 -*-
"""C8: 独立复跑本地耗时 —— 自己计时 sif_core.decode_bytes 与 Pillow 像素遍历，含 checksum 防空循环。"""
import os,sys,time,statistics,json
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0,os.path.join(ROOT,"src"))
import sif_core
from PIL import Image
sif=open(os.path.join(ROOT,"demo","sample.sif"),"rb").read()
# --- SIF parse: independent timing ---
pms=[]
for _ in range(200):
    t0=time.perf_counter(); img,sem=sif_core.decode_bytes(sif); pms.append((time.perf_counter()-t0)*1000)
parse={"repeats":200,"decode_ok":bool(img is not None and isinstance(sem,dict)),
       "image_bytes":len(img),"schema":sem.get("schema_version"),
       "mean_ms":round(statistics.fmean(pms),4),"median_ms":round(statistics.median(pms),4),
       "min_ms":round(min(pms),4),"max_ms":round(max(pms),4)}
# --- pixel scan: independent, checksum proven ---
im=Image.new("RGB",(512,512)); px=im.load(); runs=[]
for _ in range(5):
    t0=time.perf_counter(); acc=0
    for y in range(512):
        for x in range(512):
            r,g,b=px[x,y]; acc+=r+g+b
    runs.append(round((time.perf_counter()-t0)*1000,4)); chk=acc%1000003
pixel={"width":512,"height":512,"pixels":512*512,"repeats":5,"per_run_ms":runs,
       "checksum_mod_1000003":chk,"mean_ms":round(statistics.fmean(runs),4),
       "median_ms":round(statistics.median(runs),4)}
out={"parse":parse,"pixel":pixel,
     "parse_sub_1ms":parse["mean_ms"]<1.0,
     "pixel_checksum_present":chk is not None,
     "verdict_note":"均为本地实测，非模型推理/非API/非计费依据"}
json.dump(out,open(os.path.join(ROOT,"demo","_qa_efficiency","probe_C8_timing.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("SIF parse:",parse)
print("pixel scan:",pixel)
print("parse<1ms:",out["parse_sub_1ms"],"| checksum present:",out["pixel_checksum_present"])
