# 常规视觉读图 vs SIF FastRead 读语义 —— 真实口径效率对比

- 生成时间：`2026-12-10T08:23:59+08:00`（shell `date -Iseconds` 实取）
- data_status: `示例/虚构`
- token_method: `tiktoken o200k_base (real tokenizer)`
- vision_method: `OpenAI 官方 32px patch 规则建模`

## 1. 主对比表（三口径分列，禁止混用）

| 对比对象 | 口径 | 计量值 | 是否 API 实测 | 备注 |
|---|---|---:|---|---|
| 常规视觉读图 64×64 | 官方 32px patch 规则（乘数前） | 4 patch | 否（规则建模） | ceil(64/32)×ceil(64/32)=2×2；billable 未取值（数据不足） |
| 常规视觉读图 512×512 | 官方 32px patch 规则（乘数前） | 256 patch | 否（规则建模） | ceil(512/32)×ceil(512/32)=16×16；billable 未取值（数据不足） |
| SIF 全量 prompt | tiktoken 真实 token | 835 token | 否（本地 tokenizer 实测） | 1242 字符；旧估算 877 仅并列 |
| SIF 切片 describe（紧凑） | tiktoken 真实 token | 276 token | 否（本地 tokenizer 实测） | 608 字符；旧估算 301 |
| SIF 切片 describe（渲染提示词） | tiktoken 真实 token | 463 token | 否（本地 tokenizer 实测） | 1047 字符；相对全量 1.80x |
| SIF 切片 objects（紧凑） | tiktoken 真实 token | 171 token | 否（本地 tokenizer 实测） | 438 字符；旧估算 132 |
| SIF 切片 objects（渲染提示词） | tiktoken 真实 token | 395 token | 否（本地 tokenizer 实测） | 1136 字符；相对全量 2.11x |
| SIF 切片 ocr（紧凑） | tiktoken 真实 token | 144 token | 否（本地 tokenizer 实测） | 370 字符；旧估算 114 |
| SIF 切片 ocr（渲染提示词） | tiktoken 真实 token | 337 token | 否（本地 tokenizer 实测） | 992 字符；相对全量 2.48x |
| SIF 切片 spatial（紧凑） | tiktoken 真实 token | 229 token | 否（本地 tokenizer 实测） | 602 字符；旧估算 181 |
| SIF 切片 spatial（渲染提示词） | tiktoken 真实 token | 479 token | 否（本地 tokenizer 实测） | 1349 字符；相对全量 1.74x |
| SIF 切片 provenance（紧凑） | tiktoken 真实 token | 153 token | 否（本地 tokenizer 实测） | 496 字符；旧估算 169 |
| SIF 切片 provenance（渲染提示词） | tiktoken 真实 token | 301 token | 否（本地 tokenizer 实测） | 821 字符；相对全量 2.77x |
| SIF 切片 confidence（紧凑） | tiktoken 真实 token | 225 token | 否（本地 tokenizer 实测） | 877 字符；旧估算 266 |
| SIF 切片 confidence（渲染提示词） | tiktoken 真实 token | 445 token | 否（本地 tokenizer 实测） | 1385 字符；相对全量 1.88x |

## 2. 真实压缩比 vs 旧估算压缩比（并列表）

| 意图 | 紧凑切片真 token | 真实压缩比（真 token） | 旧报告压缩比（历史字符比） | 旧估算 token（历史） |
|---|---:|---:|---:|---:|
| describe | 276 | 3.03x | 2.05x | 301 |
| objects | 171 | 4.88x | 2.84x | 132 |
| ocr | 144 | 5.80x | 3.37x | 114 |
| spatial | 229 | 3.65x | 2.07x | 181 |
| provenance | 153 | 5.46x | 2.51x | 169 |
| confidence | 225 | 3.71x | 1.42x | 266 |

差异原因：旧估算口径为 CJK 字符 1.5 / 其他字符 0.3 后向上取整，并非真实 BPE；差异来源：①旧报告压缩比是字符比不是 token 比；②估算把 ASCII 结构符按 0.3 低估（紧凑 JSON 以 ASCII 标点/键名为主，真实 BPE 约 2.5 字符/token）；③历史快照全量文本 1246 字符，当前 build_prompt 为 1242 字符，故旧估算 877 vs 当前同文本 873。
口径说明：真实压缩比 = 全量真 token / 紧凑切片真 token；旧报告压缩比 = 全量字符 / 切片字符（历史 bench 口径，本质是字符比而非 token 比）。

## 3. 视觉 patch 规则与边界

- 规则：patch_count = ceil(width/32) * ceil(height/32)
- 乘数：billable token = patch_count × multiplier，multiplier 依模型而异；官方文档可抓取片段未给出具体数值 → 本次未取值（数据不足），不编造计费 token。
- 预算：主理人查证官方公开文档：gpt-5.4/5.5 有 patch budget（2500/10000，超出按官方规则缩放）；gpt-4o/4.1 采用 tile 规则（low 档固定 / high 档按 tile）。预算/tile 规则与 patch 口径不同，本基准只做 32px patch 建模，不外推计费值。

| 尺寸 | cols | rows | patch_count（乘数前） | billable token |
|---|---:|---:|---:|---|
| 64×64 | 2 | 2 | 4 | 数据不足（multiplier 未取值） |
| 512×512 | 16 | 16 | 256 | 数据不足（multiplier 未取值） |

## 4. 本地耗时（非模型推理）

- SIF 解析：repeats=200，均值 0.0292 ms，中位 0.0284 ms。纯本地 SIF trailer 解析（magic 反向定位 + payload_len/CRC32 校验 + JSON schema 校验），不代表模型推理延迟、不代表 API 往返耗时。
- 像素遍历：512×512，repeats=5，均值 10.6964 ms，中位 10.6161 ms。仅本地像素遍历（Pillow Image.load() 逐像素访问），非模型推理、非 API 计费；checksum 用于证明像素确被读取（防止空循环）。

## 5. 诚实边界（逐条）

1. 512×512 图在官方 patch 口径下约 256 patches（乘数前），SIF ocr 紧凑切片 144 真 token → 更省；但 SIF 渲染后提示词为 337 真 token，反而多于 256 patches（乘数前），优势在渲染口径下反转。
2. 64×64 小图仅 4 patches（乘数前；远程计费 low 档为固定 token），SIF 切片 144–229 真 token → 小图场景 SIF 未必更省，不能宣称普遍优势。
3. 视觉侧 token 是官方规则的建模值（且 multiplier 未取值），不是 API 实测账单；文本侧是 tiktoken 真实计数，也不是任何模型的实际计费账单。两者均非真实费用。
4. 推理延迟、准确率、费用：数据不足（不接真实 API、demo 语义为示例/虚构），一律不给出数字，仅提供本地解析/像素遍历耗时并明确标注非模型推理。
5. 省 token 的适用条件：大图 + 窄意图 + 紧凑切片 + 高分辨率场景；全量注入或渲染提示词时优势消失甚至反转（见边界 1/2）。

## 6. 适用 / 不适用矩阵

| 场景 | 结论 | 依据 |
|---|---|---|
| 大图 + 窄意图 + 紧凑切片 | 适用（省 token） | 512×512 视觉 256 patches（乘数前） vs ocr 紧凑 144 真 token |
| 小图（64×64） | 不适用 / 未必更省 | 4 patches（乘数前）/ low 档固定 token vs 切片 144–229 真 token |
| 全量注入 prompt | 不适用 | 全量 835 真 token，无切片压缩 |
| 渲染后提示词 | 不适用 / 反转 | ocr 渲染 337 真 token > 512×512 的 256 patches（乘数前） |
| 推理延迟 / 准确率 / 费用 | 数据不足 | 不接 API、语义示例/虚构，不给出数字 |

## 7. 复现

```bash
python src/efficiency_bench.py
python -c "import json;json.load(open('demo/efficiency_results.json',encoding='utf-8'))"
sha256sum -c DELIVERABLES_T19.sha256
```

注：重跑会用 shell `date -Iseconds` 刷新时间戳并重新实测本地耗时，因此 JSON/MD 内容会变化；DELIVERABLES_T19.sha256 固定的是交付快照。
