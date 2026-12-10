"""SIF 格式转换 / 智能编码库命令行（纯叠加，不改 sif_cli.py）。

用法：
    python src/sif_convert.py sif2png   --sif X.sif --out X.png [--force]
    python src/sif_convert.py png2sif   --image X.png --out X.sif [--force]
                                        [--caption "..."] [--semantic S.json]
    python src/sif_convert.py inspect   --sif X.sif
    python src/sif_convert.py describe  --sif X.sif
    python src/sif_convert.py answer    --sif X.sif --question "图里有什么？"
    python src/sif_convert.py intent    --sif X.sif [--question "..."]
    python src/sif_convert.py info

诚实边界：png2sif 不带 --semantic 时生成的是「示例/虚构」占位语义骨架，
不是真实识别结果；要写入真实识别请用 --semantic 传符合 T2 schema 的 JSON。
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sif_core import SIFError  # noqa: E402
from sif_smart import SmartSIF  # noqa: E402


def _emit(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(
        prog="sif_convert.py",
        description="SIF 智能编码库：.sif <-> 常规图片格式转换 + 智能读取",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("sif2png", help=".sif -> 常规 PNG（底图是 PNG 时字节零改动透传）")
    p.add_argument("--sif", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--force", action="store_true", help="覆盖已存在的输出文件")

    p = sub.add_parser("png2sif", help="常规图片（PNG/JPEG/WebP…）-> .sif")
    p.add_argument("--image", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--force", action="store_true")
    p.add_argument("--caption", help="占位 caption（不传则用默认示例占位文本）")
    p.add_argument("--semantic", help="符合 T2 v1.0.0 schema 的真实语义 JSON 文件路径")

    p = sub.add_parser("inspect", help=".sif -> 结构化元信息与完整性检查")
    p.add_argument("--sif", required=True)

    p = sub.add_parser("describe", help=".sif -> 语义摘要（免像素读取）")
    p.add_argument("--sif", required=True)

    p = sub.add_parser("answer", help=".sif + 问题 -> FastRead 字段切片极简提示词")
    p.add_argument("--sif", required=True)
    p.add_argument("--question", required=True)
    p.add_argument("--min-confidence", type=float, default=0.7)
    p.add_argument("--max-tokens", type=int)

    p = sub.add_parser("intent", help=".sif -> AI 生成意图智能解码（零外联，缺块软降级）")
    p.add_argument("--sif", required=True)
    p.add_argument("--question")

    sub.add_parser("info", help="打印库能力清单与诚实边界声明")

    args = parser.parse_args()
    lib = SmartSIF()
    try:
        if args.command == "sif2png":
            _emit(lib.sif_to_png(args.sif, args.out, overwrite=args.force))
        elif args.command == "png2sif":
            sem = None
            if args.semantic:
                sem = json.loads(Path(args.semantic).read_text(encoding="utf-8"))
            _emit(lib.png_to_sif(
                args.image, args.out, caption=args.caption,
                semantic=sem, overwrite=args.force,
            ))
        elif args.command == "inspect":
            _emit(lib.inspect(args.sif))
        elif args.command == "describe":
            print(lib.describe(args.sif))
        elif args.command == "answer":
            print(lib.answer(
                args.sif, args.question,
                min_confidence=args.min_confidence, max_tokens=args.max_tokens,
            ))
        elif args.command == "intent":
            print(lib.intent(args.sif, args.question))
        elif args.command == "info":
            _emit(lib.info())
    except (SIFError, OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
