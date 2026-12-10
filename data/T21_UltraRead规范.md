# T21 UltraRead 微语义卡规范（纯叠加层）

- 数据声明：**示例/虚构**。所有卡片源自 `demo/semantic.json` 的虚构语义，不代表真实 AI 识别结果。
- token 方法：**tiktoken o200k_base（real tokenizer，真实计数）**，非字符估算。
- 时间戳来源：shell `date -Iseconds` 实取，写入 `demo/ultraread_results.json` 的 `generated_at` 与本报告生成时间；禁止手算/硬编码。
- 本规范为 T1–T20 之上的**纯叠加**：不修改 SIF v1 布局、三类异常、历史 47 断言、任何既有源码/数据/清单/manifest 与 viewer。

> 生成时间戳（shell `date -Iseconds` 实取）：2026-12-10T08:48:49+08:00

## 1. 需求—实现映射表（R1–R5）

| 编号 | 需求 | 实现落点 | 满足方式 |
|---|---|---|---|
| R1 | 三层卡（L0 微卡 / L1 窄答案卡 / L2 完整图意卡） | `src/ultra_read.py`：`derive_micro_card` / `derive_answer_card` / `derive_full_card` | L0 四风格、L1 六意图、L2 取 `caption.short` 原文 |
| R2 | 程序化派生（禁硬编码答案词） | 上述三个 `derive_*` 全部读 semantic 字段拼装；`_ZH_LABEL` 仅做类别/属性到中文映射 | 反硬编码探针 `demo/_qa_ultra/probe_derive.py`：改 cup→book、tags/ocr/short 改写后 8/8 PASS |
| R3 | 真实 tokenizer（禁旧估算冒充） | `count_tokens()` 用 tiktoken `o200k_base`；缺依赖 `SystemExit` 硬失败 | 分母 = `build_prompt(semantic)` 真 token = 835；旧 3.37x 字符估算独立陈列、不混用 |
| R4 | 诚实边界（5 条） | JSON 顶层 `claim_boundary` + 本报告第 6 节 + CLI 末行提示 | 逐条落地，见第 6 节 |
| R5 | 可复现 | `python src/ultra_read.py` 一键产出 JSON+MD；`DELIVERABLES_T21.sha256` 实测校验；CLI 独立入口 | 命令见第 7 节；哈希 `sha256sum -c` 全 OK |

## 2. 三层卡片定义

- **L0 微语义卡**：极短、只保留关键词/标签/关系的图意线索，不做完整句子。四种 style：
  - `keywords` 关键词堆叠：`objects[].attributes`（颜色/材质短标签）+ `objects[].category` + `caption.tags` 补缺。
  - `minimal` 极简图意：颜色前缀 + 类别短标签 + 非场景标签，去空格极致压缩。
  - `structured` 结构化标签：`category:attr,attr | ...` + 补缺 tag。
  - `tags_relation` 标签+关系：`subject predicate object`（来自 `spatial_relations`）+ 补缺 tag。
- **L1 窄答案卡**：只回答一个意图，六意图：
  - `describe` 场景标签 + 物体 + 属性（去重、紧凑）。
  - `objects` `objects[].category` → 中文，顿号连接。
  - `ocr` `ocr.texts[].content` 空格连接。
  - `spatial` `spatial_relations` → 中文谓词连接。
  - `provenance` `provenance.pipeline_name` + version。
  - `confidence` 各 confidence 字段取 min/max/mean。
- **L2 完整图意卡**：`caption.short` 原文，**信息论下限基线**，不加工。

## 3. 派生命中表（字段来源）

| 卡片 | 取数字段 | 映射/处理 |
|---|---|---|
| L0 keywords | objects[].attributes, objects[].category, caption.tags | 短属性标签（白/瓷/木…）；`_ZH_LABEL` 中文；映射缺失回退原串并标 `(未映射)` |
| L0 minimal | objects[].attributes（颜色）, objects[].category, caption.tags（非场景） | `_ZH_MINI_LABEL` 短词；去空格拼接 |
| L0 structured | objects[].category+attributes, caption.tags | 保留英文原标签 + `:` 属性；`\|` 分隔 |
| L0 tags_relation | spatial_relations[subject/predicate/object], caption.tags | 保留英文 id/predicate；补缺 tag |
| L1 describe | caption.tags（非物体）, objects[].category, objects[].attributes | 去重聚合 |
| L1 objects | objects[].category | `cup→杯 / table→桌 / saucer→杯碟` |
| L1 ocr | ocr.texts[].content | 原样拼接 |
| L1 spatial | spatial_relations + objects[].id→category | `on→在…上 / above→在…上方` |
| L1 provenance | provenance.pipeline_name, pipeline_version | 原样拼接 |
| L1 confidence | caption/objects/ocr 的 confidence | min/max/mean，两位小数 |
| L2 full | caption.short | 原文直出 |

中文类别映射 `_ZH_LABEL` 含：cup→杯、table→桌、saucer→杯碟、steam→热气、indoor→室内、ceramic→陶瓷、white→白 等；**映射缺失回退原英文串并标注 `(未映射)`，不凭空造词**。

## 4. 完整 token 对比表（分母 = build_prompt 真 token = 835）

来源：`demo/ultraread_results.json` / `demo/ultraread_report.md`（均由 `python src/ultra_read.py` 实测生成）。

| 层级 | 卡片 | 文本 | 真 token | ratio |
|---|---|---|---:|---:|
| 分母 | 全量 build_prompt | （1242 字符完整语义提示词） | 835 | 1.00x |
| L0 | keywords | 白瓷杯 桌 杯碟 室内 热气 | 15 | 55.67x |
| L0 | minimal | 白杯桌子带碟冒热气 | 10 | 83.50x |
| L0 | structured | cup:ceramic,white \| table \| saucer \| indoor \| steam | 15 | 55.67x |
| L0 | tags_relation | cup on saucer, cup above table, indoor, steam | 12 | 69.58x |
| L1 | describe | 场景标签：室内、热气；物体：杯、桌、杯碟；属性：陶瓷、白、带把 | 31 | 26.94x |
| L1 | objects | 杯、桌、杯碟 | 7 | 119.29x |
| L1 | ocr | MUG 杯子 | 5 | 167.00x |
| L1 | spatial | 杯在…上杯碟，杯在…上方桌 | 14 | 59.64x |
| L1 | provenance | [示例/虚构] sif-demo-pipeline v1.0.0 | 17 | 49.12x |
| L1 | confidence | 最低0.82 最高0.95 均值0.90 | 15 | 55.67x |
| L2 | caption_short | 一只白色陶瓷杯放在木桌上，杯碟相衬，杯口升起热气 | 27 | 30.93x |

**信息论天花板**：L2 完整图意 27 token，835/27 = **30.93x（约 31x）**。这是"让 AI 完整知道图意"的数学下限，纯工程无法突破；50x 以上只能来自丢信息的 L0/L1 卡。

**主理人探针对照（逐项 MATCH）**：

| 探针项 | 期望 | 实测 | 结论 |
|---|---|---|---|
| full | 835 tok | 835 tok | MATCH |
| keywords | 15 tok / 55.67x | 15 tok / 55.67x | MATCH |
| minimal | 10 tok / 83.50x | 10 tok / 83.50x | MATCH |
| ocr 答案 | 5 tok / 167x | 5 tok / 167.00x | MATCH |
| caption.short | 27 tok / 30.93x | 27 tok / 30.93x | MATCH |

（structured 实测 15 tok / 55.67x，主理人早期探针为「cup:white,ceramic | table:wood | saucer | steam:3」16 tok / 52.19x；差异来自属性顺序与 `with_handle` 不在短标签白名单——本轮以程序化派生结果为准，且同为 50x 档。）

## 5. 反硬编码自测

`python demo/_qa_ultra/probe_derive.py`：把 `cup→book`、attributes 改掉、tags 改掉、ocr 改 `NEWS`、short 改写，八张卡全部随字段变化，0 FAIL。证明派生非字符串常量。

## 6. 诚实边界（逐条，不可省略）

1. **信息论硬顶**：完整图意需 27 token ≈ 31x，纯工程压缩无法突破；不得宣称"完整知道图内容还 50x"。50x 以上只可能出现在丢信息的卡上。
2. **50–100x 的代价是信息量减少**：L0/L1 只保留关键词或单一意图答案，不是全量语义；ratio 越高信息越少，二者不可兼得。
3. **旧估算 vs 真实分列**：旧 3.37x 是字符比估算，本轮是 tiktoken o200k_base 真 token；两者口径不同，不可混用、不可相加。
4. **不接 API、语义示例虚构**：所有卡片源自 demo 虚构语义，不代表真实识别结果；推理延迟 / 准确率 / 费用数据不足，本轮不给出任何数字。
5. **视觉侧跨口径不可换算费用**：图像 patch 数（64px=4 / 512px=256）只是 OpenAI 官方 patch 规则的建模乘数，属"乘数前、非费用"，不可与 token 直接相加或换算费用。

## 7. 复现命令（时间戳 shell 实取）

```bash
cd C:/Users/Administrator/WorkBuddy/2026-12-10-02-54-44/semantic-image-format

date -Iseconds                              # 实取时间戳
python src/ultra_read.py                    # 产出 demo/ultraread_results.json + ultraread_report.md
python src/ultra_cli.py --sif demo/sample.sif --intent ocr --style keywords  # CLI 增量（不改既有 CLI）
python demo/_qa_ultra/probe_derive.py       # 反硬编码自测
python src/selftest.py                      # 既有 47 断言零改动
sha256sum -c DELIVERABLES_T21.sha256        # 新增交付物哈希校验
```

## 8. 未做 / 边界

- 不接任何真实大模型 API；不产生延迟/准确率/费用数字（数据不足）。
- 不改任何既有文件：src 下 13 个 .py、SPEC.md、demo 既有文件、data/T1–T20、各 DELIVERABLES*.sha256、viewer、demo/_qa_* 与 _obs01 全部保持原哈希。
- 视觉 patch 乘数仅作规则建模陈列，未取值、未换算费用（跨口径不可加）。
- 本规范不构成验收结论；独立验收交 evolution-qa-agent。
