# UltraRead 微语义卡 token 对比报告

> 数据声明：示例/虚构；token 方法：tiktoken o200k_base (real tokenizer)。
> 时间戳（shell `date -Iseconds` 实取）：2026-12-10T08:50:55+08:00
> ratio 分母 = build_prompt(semantic) 真 token = 835（全量语义层）。

## 三层卡片 token 对比

| 层级 | 风格/意图 | token | ratio（vs 全量） | 文本 |
|---|---|---:|---:|---|
| L0 微卡 | keywords | 15 | 55.67x | 白瓷杯 桌 杯碟 室内 热气 |
| L0 微卡 | minimal | 10 | 83.50x | 白杯桌子带碟冒热气 |
| L0 微卡 | structured | 15 | 55.67x | cup:ceramic,white \| table \| saucer \| indoor \| steam |
| L0 微卡 | tags_relation | 12 | 69.58x | cup on saucer, cup above table, indoor, steam |
| L1 窄答案 | describe | 31 | 26.94x | 场景标签：室内、热气；物体：杯、桌、杯碟；属性：陶瓷、白、带把 |
| L1 窄答案 | objects | 7 | 119.29x | 杯、桌、杯碟 |
| L1 窄答案 | ocr | 5 | 167.00x | MUG 杯子 |
| L1 窄答案 | spatial | 14 | 59.64x | 杯在…上杯碟，杯在…上方桌 |
| L1 窄答案 | provenance | 17 | 49.12x | [示例/虚构] sif-demo-pipeline v1.0.0 |
| L1 窄答案 | confidence | 15 | 55.67x | 最低0.82 最高0.95 均值0.90 |
| L2 完整图意 | caption_short | 27 | 30.93x | 一只白色陶瓷杯放在木桌上，杯碟相衬，杯口升起热气 |

## 信息论天花板

- 完整图意基线 caption.short = 27 token，835/27 = 30.93x（约 31x）。
- 纯工程压缩无法突破该下限；50x 以上只能来自丢信息的 L0/L1 卡。

## 诚实边界

1. 信息论硬顶：完整图意需 27 token（约 31x），纯工程压缩无法突破；不得宣称「完整知道图内容还 50x」。50x 以上只可能出现在丢信息的卡上。
2. 50–100x 的代价是信息量减少：L0/L1 只保留关键词或单一意图答案，不是全量语义；ratio 越高信息越少，二者不可兼得。
3. 旧估算 vs 真实分列：旧 3.37x 是字符比估算，本轮是 tiktoken o200k_base 真 token；两者口径不同，不可混用、不可相加。
4. 不接 API、语义示例虚构：所有卡片源自 demo 虚构语义，不代表真实识别结果；推理延迟 / 准确率 / 费用数据不足，本轮不给出任何数字。
5. 视觉侧跨口径不可换算费用：图像 patch 数（64px=4 / 512px=256）只是 OpenAI 官方 patch 规则的建模乘数，属「乘数前、非费用」，不可与 token 直接相加或换算费用。
