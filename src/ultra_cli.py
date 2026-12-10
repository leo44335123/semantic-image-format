"""UltraRead 独立 CLI（纯新增，不修改 sif_cli.py 及任何既有 CLI）。

用法：
    python src/ultra_cli.py --sif demo/sample.sif --intent ocr [--style keywords]
    python src/ultra_cli.py --sif demo/sample.sif --style minimal

读取 .sif 复用 sif_core.decode_bytes；派生卡片复用 ultra_read；token 为真 tokenizer。
不调用任何外部 API。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
from sif_core import SIFError, decode_bytes  # noqa: E402
from build_prompt import build_prompt  # noqa: E402
from ultra_read import (  # noqa: E402
    DATA_STATUS, TOKEN_METHOD, count_tokens, derive_answer_card,
    derive_full_card, derive_micro_card,
)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="ultra_cli.py",
        description="UltraRead 微语义卡：读 .sif -> 派生卡片 -> 真 token / ratio",
    )
    parser.add_argument("--sif", required=True, help="输入 .sif 路径")
    parser.add_argument("--intent", help="L1 意图: describe/objects/ocr/spatial/provenance/confidence")
    parser.add_argument("--style", help="L0 风格: keywords/minimal/structured/tags_relation")
    parser.add_argument("--full", action="store_true", help="输出 L2 完整图意卡")
    args = parser.parse_args(argv)

    try:
        _, semantic = decode_bytes(Path(args.sif).read_bytes())
    except (SIFError, OSError, ValueError) as exc:
        print("错误：%s" % exc, file=sys.stderr)
        return 1

    full_tokens = count_tokens(build_prompt(semantic))

    if args.intent:
        text = derive_answer_card(semantic, args.intent)
        label = "L1/%s" % args.intent
    elif args.style:
        text = derive_micro_card(semantic, args.style)
        label = "L0/%s" % args.style
    elif args.full:
        text = derive_full_card(semantic)
        label = "L2/caption_short"
    else:
        text = derive_micro_card(semantic, "keywords")
        label = "L0/keywords (默认)"

    tokens = count_tokens(text)
    ratio = round(full_tokens / tokens, 2) if tokens else None
    print("数据声明: %s | token 方法: %s" % (DATA_STATUS, TOKEN_METHOD))
    print("卡片: %s" % label)
    print("文本: %s" % text)
    print("真 token: %d" % tokens)
    print("全量分母 token: %d" % full_tokens)
    print("ratio: %s" % ("%.2fx" % ratio if ratio is not None else "数据不足"))
    print("边界: 50x 以上以丢弃信息为代价；完整图意约 31x 为信息论硬顶。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
