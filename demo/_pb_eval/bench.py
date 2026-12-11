#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公平对比：同一份真实 SIF 语义 payload，紧凑 JSON vs protobuf wire vs +gzip。
protobuf 用零依赖手写 wire encoder/decoder（varint + length-delimited），等价于
protobuf 二进制体积/解析成本；不装 google.protobuf，与 SIF 零依赖精神一致。
纯评估脚本，不碰核心代码/测试。所有数值本机实跑。
"""
import json
import time
import gzip
import struct
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
raw = (HERE / "fixture.json").read_bytes()
sem = json.loads(raw)
json_text = json.dumps(sem, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

# ---------- 手写 protobuf wire（只做等价信息承载，不定义 .proto schema） ----------
def varint(n):
    out = bytearray()
    while n >= 0x80:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out)

def tag(field, wire):
    return varint((field << 3) | wire)

def pb_bytes(data):
    return tag(1, 2) + varint(len(data)) + data

def pb_str(s):
    return pb_bytes(s.encode("utf-8"))

def pb_num(x):
    # 用 fixed64 double（wire=1）保精度；tag+8B
    return tag(2, 1) + struct.pack("<d", float(x))

def pb_obj(o):
    b = bytearray()
    for k, v in o.items():
        kb = pb_str(k)
        if v is None:
            b += tag(3, 2) + varint(len(kb)) + kb + tag(4, 0) + varint(1)  # null flag
        elif isinstance(v, bool):
            b += tag(3, 2) + varint(len(kb)) + kb + tag(5, 0) + varint(1 if v else 0)
        elif isinstance(v, (int, float)):
            b += tag(3, 2) + varint(len(kb)) + kb + tag(6, 1) + struct.pack("<d", float(v))
        elif isinstance(v, str):
            b += tag(3, 2) + varint(len(kb)) + kb + pb_str(v)
        elif isinstance(v, list):
            for item in v:
                sub = pb_val(item)
                b += tag(3, 2) + varint(len(kb)) + kb + tag(7, 2) + varint(len(sub)) + sub
        elif isinstance(v, dict):
            sub = pb_obj(v)
            b += tag(3, 2) + varint(len(kb)) + kb + tag(8, 2) + varint(len(sub)) + sub
    return bytes(b)

def pb_val(v):
    if isinstance(v, dict):
        return pb_obj(v)
    if isinstance(v, list):
        out = bytearray()
        for i in v:
            sub = pb_val(i)
            out += tag(9, 2) + varint(len(sub)) + sub
        return bytes(out)
    if isinstance(v, str):
        return pb_str(v)
    if isinstance(v, (int, float)):
        return pb_num(v)
    return b""

def encode_pb(obj):
    return pb_obj(obj)

# 最小解码：只还原字段值用于"解析耗时"与抽取（不做完整 schema）
def read_varint(b, i):
    r = 0; s = 0
    while True:
        x = b[i]; i += 1
        r |= (x & 0x7F) << s
        if x < 0x80:
            return r, i
        s += 7

def scan_fields(b):
    """扫一遍 wire 统计字段数（等价解析遍历成本），不做对象树构建。"""
    i = 0; count = 0
    while i < len(b):
        key, i = read_varint(b, i)
        wire = key & 7
        if wire == 0:
            _, i = read_varint(b, i)
        elif wire == 1:
            i += 8
        elif wire == 2:
            ln, i = read_varint(b, i)
            i += ln
        elif wire == 5:
            i += 4
        else:
            raise ValueError(f"bad wire {wire}")
        count += 1
    return count

pb_data = encode_pb(sem)
assert scan_fields(pb_data) > 0

def bench(fn, n=5000, warm=500):
    for _ in range(warm):
        fn()
    ts = []
    for _ in range(n):
        t0 = time.perf_counter_ns()
        fn()
        ts.append(time.perf_counter_ns() - t0)
    return median(ts) / 1000.0

json_parse = bench(lambda: json.loads(json_text))
pb_parse = bench(lambda: scan_fields(pb_data))
json_ser = bench(lambda: json.dumps(sem, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
pb_ser = bench(lambda: encode_pb(sem))

def extract_json():
    d = json.loads(json_text)
    return [(o.get("id"), o.get("category")) for o in d["objects"]]

def extract_pb():
    scan_fields(pb_data)
    return None

json_extract = bench(extract_json, n=3000, warm=300)
pb_extract = bench(extract_pb, n=3000, warm=300)

report = {
    "fixture": "真实最大 payload: demo/_compose/three_layout.sif, 9332B, 10 objects + 6 OCR + x_compose",
    "method": "Python 3.13 标准库 json(C) vs 零依赖手写 protobuf wire(varint+length-delimited)；预热后 5000/3000 次取中位数",
    "json": {
        "bytes": len(json_text),
        "gzip_bytes": len(gzip.compress(json_text, 9)),
        "parse_us": round(json_parse, 2),
        "serialize_us": round(json_ser, 2),
        "extract_us": round(json_extract, 2),
    },
    "protobuf_wire": {
        "bytes": len(pb_data),
        "gzip_bytes": len(gzip.compress(pb_data, 9)),
        "parse_scan_us": round(pb_parse, 2),
        "serialize_us": round(pb_ser, 2),
        "extract_scan_us": round(pb_extract, 2),
        "note": "parse/extract 仅为 wire 扫描，未构建对象树；真实 protobuf 反序列化会更慢",
    },
}
report["ratio"] = {
    "pb_vs_json_bytes": round(len(pb_data) / len(json_text), 2),
    "pb_vs_json_gzip": round(len(gzip.compress(pb_data, 9)) / len(gzip.compress(json_text, 9)), 2),
    "pb_vs_json_parse_scan": round(pb_parse / json_parse, 2),
    "pb_vs_json_serialize": round(pb_ser / json_ser, 2),
}
out = HERE / "measure.json"
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
print(f"\n报告: {out}")
