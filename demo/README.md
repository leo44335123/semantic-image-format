# SIF v1 演示：只读语义文本，不看像素

> 本目录由 `python src/make_demo.py` 生成。
> **数据声明：demo 中全部识别字段（类别、bbox、置信度、OCR 文字、颜色、关系、风格）均为「示例/虚构」，仅用于演示 SIF v1 容器与读取流程，不代表任何真实 AI 识别结果。** 唯一真值是 `provenance.recognition_time`，由 shell `date -Iseconds` 实取。
> 本 demo **不调用真实大模型 API**，也不声称做过真实图像识别。

## 运行步骤（在项目根目录 `semantic-image-format/` 下执行）

```bash
# 0) 生成底图 + 示例语义 + .sif 文件
python src/make_demo.py

# 1) 真实自测（V1-V6 + V8，全部断言必须通过）
python src/selftest.py

# 2) 用 CLI 重新编码一次（应得到与 sample.sif 完全一致的字节）
python src/sif_cli.py encode --image demo/base.png --semantic demo/semantic.json --out demo/reencoded.sif

# 3) 解码：拆出语义 JSON 与原始底图
python src/sif_cli.py decode --sif demo/sample.sif --out-semantic demo/decoded_semantic.json --out-image demo/decoded_base.png

# 4) 免识别演示：把语义层转成中文提示词文本
python src/sif_cli.py prompt --sif demo/sample.sif --question "图里有什么？"
```

## "免识别"演示怎么讲

第 4 步打印的是一段**自包含的中文文本**：一句话描述、详细描述、物体类别与位置、OCR 文字、视觉风格、空间关系、溯源摘要。把这段文本单独给一个人或一个大语言模型（作为纯文本上下文），**不给图片**，对方仍能回答"图里有什么"——因为答案已经写在语义层里，不需要逐像素识别。

这正是用户设想的落点："图片自带 AI 已经识别的数据，大模型不用识别就能认出内容"。但要诚实说明两点：

1. 主流大模型不会自动读取 `.sif` trailer；必须有 `sif_cli.py prompt` 这样的解析器把语义层转成文本并注入上下文（见 `SPEC.md` 第七节 🔴 1）。
2. 本 demo 只证明"提示词文本信息充分"（由 `selftest.py` 的 V5 断言机械验证），**没有调用真实大模型做问答**；真实效果取决于注入方式，不在本轮范围。

## 底图

`base.png` 是 `src/make_demo.py` 用 Python 标准库 `zlib` + `struct` 手写的最小合法 64×64 RGB PNG：米色墙、下方木桌、浅色杯碟、中间白色陶瓷杯（含环形杯把、杯口饮品液面、三缕热气）。语义层相应标注 `cup` / `table` / `saucer`、`OCR: MUG / 杯子`。追加 trailer 后 PNG 签名、IHDR/IDAT/IEND 块与块 CRC 全部完好（V6 断言验证），普通看图软件照常打开。

> 场景替换（2026-12-10 05:05 +08:00）：原示例为"橘猫坐窗边"，按主理人要求整体换成"陶瓷杯放木桌"；底图、语义、AI 意图、水印载荷、自测期望值与相关规范文档同步更新。`decoded_semantic.json` / `decoded_base.png` / `reencoded.sif` / `prompt_输出示例.txt` / `ai_decode_输出示例.txt` 均为新场景产物，重编码与解码底图逐字节一致。
