"""SIF Video CLI —— 视频 .sif 的探测 / 转换 / 智能读取（纯叠加，不改既有 CLI）。

用法：
    python src/sif_video_cli.py info
    python src/sif_video_cli.py probe --video demo/sif_explainer.mp4
    python src/sif_video_cli.py video2sif --video in.mp4 --out out.sif [--scenes scenes.json]
    python src/sif_video_cli.py sif2video --sif out.sif --out back.mp4
    python src/sif_video_cli.py inspect --sif out.sif
    python src/sif_video_cli.py describe --sif out.sif
    python src/sif_video_cli.py timeline --sif out.sif
    python src/sif_video_cli.py answer --sif out.sif --question "视频有几段场景？"

所有输出为 JSON（ensure_ascii=False）。零网络、不逐帧识别。
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sif_video import (  # noqa: E402
    answer_video,
    describe_video,
    info,
    inspect_video,
    probe_video,
    sif_to_video,
    timeline,
    video_to_sif,
)


def _dump(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def _load_scenes(path):
    if not path:
        return None
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    scenes = data.get("scenes") if isinstance(data, dict) and "scenes" in data else data
    if not isinstance(scenes, list):
        raise ValueError("--scenes 文件须为场景数组或含 scenes 数组的 object")
    return scenes


def main(argv=None):
    parser = argparse.ArgumentParser(description="SIF Video 视频 .sif 工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("info")

    p = sub.add_parser("probe")
    p.add_argument("--video", required=True)

    p = sub.add_parser("video2sif")
    p.add_argument("--video", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--scenes", help="场景时间轴 JSON 文件（数组或含 scenes 数组）")
    p.add_argument("--caption")
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("sif2video")
    p.add_argument("--sif", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--force", action="store_true")

    for name in ("inspect", "describe", "timeline"):
        p = sub.add_parser(name)
        p.add_argument("--sif", required=True)

    p = sub.add_parser("answer")
    p.add_argument("--sif", required=True)
    p.add_argument("--question", required=True)

    args = parser.parse_args(argv)

    try:
        if args.cmd == "info":
            _dump(info())
        elif args.cmd == "probe":
            _dump(probe_video(args.video))
        elif args.cmd == "video2sif":
            scenes = _load_scenes(args.scenes)
            _dump(video_to_sif(
                args.video, args.out, scenes=scenes, caption=args.caption,
                overwrite=args.force,
            ))
        elif args.cmd == "sif2video":
            _dump(sif_to_video(args.sif, args.out, overwrite=args.force))
        elif args.cmd == "inspect":
            _dump(inspect_video(args.sif))
        elif args.cmd == "describe":
            _, sem = __import__("sif_video").decode_video(Path(args.sif).read_bytes())
            print(describe_video(sem))
        elif args.cmd == "timeline":
            _, sem = __import__("sif_video").decode_video(Path(args.sif).read_bytes())
            _dump(timeline(sem))
        elif args.cmd == "answer":
            _, sem = __import__("sif_video").decode_video(Path(args.sif).read_bytes())
            print(answer_video(sem, args.question))
    except (FileNotFoundError, FileExistsError, ValueError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as exc:  # SIFError 等
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False),
              file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
