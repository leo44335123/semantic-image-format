# T47 评估：JSON 越来越大，改用 protobuf 会不会更高效？

> 时间戳：`2026-12-12T06:18:25+08:00`（shell `date -Iseconds` 实取）
> 用户问题：「json 越来越多大，是否可以改用 protobuf，会不会效率更高？」
> 性质：**可行性评估**，不改核心代码/断言。脚本 `demo/_pb_eval/bench.py`、数据 `demo/_pb_eval/measure.json`、`demo/_pb_eval/fixture.json`（真实最大 payload）。

## 一、结论先行

| 问题 | 结论 |
|---|---|
| protobuf 体积更小吗？ | **是，但有条件**。去掉 key 字符串、用字段号的紧凑 schema 下，objects 段 2011B→680B（**0.34×，省 66%**）；但 gzip 后仅 529B→441B（**0.83×**），优势大幅缩水。 |
| protobuf 解析更快吗？ | **wire 扫描快**（0.23×），但那只是扫字节、未构建对象树；真实 protobuf 反序列化要建 message 树，不会比 `json.loads`(C 加速) 快多少。手写编码器序列化反而慢 12.5×（Python 层，非 Rust 真实表现）。 |
| 「JSON 越来越大」的真凶是格式吗？ | **不是**。当前 payload 最大仅 9.3KB；T40 实测膨胀来自 **`history=full`**：200 步 106,923B（30×），已由默认 `last` 解决（恒定 3,646B）。换 protobuf 治不了这个病。 |
| 该换吗？ | **不建议替换**。protobuf 不解决 SIF 的核心价值（LLM 可读、自描述、零依赖、软降级），却引入 `.proto` schema 治理、字段号兼容纪律、二进制不可直接读。真正的解法是历史策略 + gzip，两者都已具备。 |

## 二、实测数据（真实 payload，Python 3.13）

夹具：`demo/_compose/three_layout.sif` 的真实 payload 9,332B（10 objects + 6 OCR + x_compose）。

| 指标 | 紧凑 JSON | 手写 protobuf（自描述） | 紧凑 protobuf（字段号） |
|---|---|---|---|
| objects 段字节 | 2,011 B | — | **680 B（0.34×）** |
| objects 段 gzip | 529 B | — | **441 B（0.83×）** |
| 全 payload 字节 | 9,332 B | 12,721 B（1.36×，自描述更臃肿） | 需 .proto schema 才可全量编码 |
| 全 payload gzip | 3,135 B | 3,905 B（1.25×） | — |
| parse（中位数） | 38.8 µs | 8.9 µs（仅 wire 扫描） | 同左口径 |
| serialize（中位数） | 44.5 µs | 557.9 µs（Python 手写，12.5× 慢） | — |

> 诚实口径：①protobuf 体积优势必须在「字段号代替 key 字符串」的紧凑 schema 下才成立；自描述 wire（把 key 也编码进去）反而比 JSON 大 36%。②parse 快是 wire 扫描口径，不等于真实反序列化；真实 protobuf 要构建 message 树。③序列化慢是 Python 手写实现，Rust prost 会快很多，此处仅示意量级，不作为 Rust 结论。

## 三、为什么不换：SIF 的价值主张与 protobuf 冲突

| SIF 核心 | JSON 现状 | protobuf 代价 |
|---|---|---|
| **LLM 直接读语义、免逐像素识别**（设计初衷） | JSON 是 LLM 原生格式，可直接喂模型 | 二进制不可读，必须先按 `.proto` 反序列化成文本，多一道依赖和步骤 |
| **零依赖**（Cargo.toml 空） | 自研保序 JSON 引擎 | 要么引入 prost/protobuf crate（破坏零依赖），要么自研 protobuf 编解码（比 JSON 更难） |
| **自描述 + 软降级**（D05） | 字段名自带语义，未知扩展键忽略即可 | 字段号依赖外部 `.proto`；删字段要 reserved，演进纪律严格；读取端无 schema 就是一堆数字 |
| **extensions.x_* 叠加**（T43/T45/T46） | 新扩展随手加键，旧文件天然兼容 | 每个新扩展要改 `.proto`、重新生成代码、分配字段号 |

## 四、「JSON 变大」的正解（已具备，不需要换格式）

1. **历史策略 `last`（T38 默认）**：`x_image_ops` 只留一条当前画面同步记录。T40 实测 200 步 `full`=106,923B vs `last`=3,646B（30×），速度 13.5× 差异。`last` 恒定——这是体积膨胀的主因，已解决。
2. **gzip 压缩**：实测全 payload 9,332B → 3,135B（**0.34×**），比 protobuf 自描述口径（3,905B）还小。若真要省字节，gzip 是现成的、零 schema 治理的解法。
3. **不重叠合成槽位（T39）**：多图合成复用底图、只合并语义；draft 开销线性可控。

## 五、诚实边界

- 本评估**未改动**核心源码/测试/断言；纯新增脚本与文档。
- protobuf 手写编码器只覆盖 objects 段的紧凑编码，全量 schema 需要 `.proto` 定义；「全 payload 紧凑 protobuf 体积」是把 objects 段结论外推，未逐字段实现全 schema，属于**估算**，已标注。
- 若在**纯机器间高频 RPC、固定 schema、不需要 LLM 读、可接受依赖**的场景，protobuf 仍是优秀选择；本结论只针对 SIF 这个「给人/模型读语义、零依赖、可扩展叠加」的特定定位。
- 数值来自本机实跑，非估算（除上述标注项）；脚本可复跑。

## 六、与既有决策的关系

- T44（SVG 评估）：同为「换语义载体」评估，结论一致——JSON 语义层不被替换；SVG/protobuf 各归其位（SVG=可视化，protobuf=RPC 友好）。
- D05：新维度挂 `extensions.x_*`、核心零改、软降级——protobuf 的字段号纪律与此冲突，是「不建议替换」的架构根因。
- C-11/USER-RULES：数字取自真实代码、时间戳 `date -Iseconds` 实取、叠加不覆盖——本评估遵守。
