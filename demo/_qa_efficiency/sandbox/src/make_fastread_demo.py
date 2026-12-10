"""Generate FastRead v1.0 demo artifacts from the real CLI (no API calls).

Outputs (new files only, never overwrite historical demos):
    demo/fastread_输出示例.txt   -- `ask` output for six intents
    demo/fastread_bench.txt      -- `bench` efficiency table

All timestamps come from shell `date -Iseconds` via make_demo.shell_now();
no timestamp is hardcoded. Every recognition field in demo/sample.sif is
示例/虚构, and this is stated explicitly in the generated text.
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from make_demo import shell_now  # noqa: E402

CLI = HERE / "sif_cli.py"
SAMPLE = ROOT / "demo" / "sample.sif"
OUT_EXAMPLES = ROOT / "demo" / "fastread_输出示例.txt"
OUT_BENCH = ROOT / "demo" / "fastread_bench.txt"

ASK_CASES = (
    ("describe", "请描述这张图片的内容"),
    ("objects", "图中有哪些物体？"),
    ("ocr", "图片里写了什么文字？"),
    ("spatial", "杯子相对碟子的位置关系是什么？"),
    ("provenance", "这些信息来自哪个模型和管线？"),
    ("confidence", "这些识别结果的置信度如何？"),
)


def _run(arguments):
    """Run the real CLI and return stdout; fail loudly on any error."""
    result = subprocess.run(
        [sys.executable, str(CLI)] + arguments,
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"CLI 失败（exit={result.returncode}）：{' '.join(arguments)}\n"
            f"stderr={result.stderr}"
        )
    if "Traceback" in result.stderr:
        raise RuntimeError(f"CLI 抛出异常栈：{' '.join(arguments)}\n{result.stderr}")
    return result.stdout.strip("\n")


def _body_without_cli_header(text):
    """Drop the CLI's two leading '#' metadata lines; keep the table itself."""
    return "\n".join(
        line for line in text.splitlines() if not line.startswith("# ")
    ).strip("\n")


def main():
    if not SAMPLE.exists():
        raise FileNotFoundError(f"缺少输入样本：{SAMPLE}")

    generated_at = shell_now()  # shell date -Iseconds 实取，禁止硬编码
    blocks = [
        "# FastRead v1.0 · ask 六意图输出示例",
        f"# 生成时间：{generated_at}（shell date -Iseconds 实取）",
        "# 输入：demo/sample.sif（全部识别字段均为示例/虚构，非真实识别结果）",
        "# 复现：python src/make_fastread_demo.py",
        "",
    ]
    for intent, question in ASK_CASES:
        text = _run(["ask", "--sif", str(SAMPLE), "--question", question])
        blocks.extend([
            f"===== 意图 {intent} ｜ 问题：{question} =====",
            text,
            "",
        ])
    OUT_EXAMPLES.write_text("\n".join(blocks), encoding="utf-8")

    bench_stdout = _run(["bench", "--sif", str(SAMPLE)])
    bench_header = [
        "# FastRead v1.0 · bench 效率对比",
        f"# 生成时间：{generated_at}（shell date -Iseconds 实取）",
        "# 输入：demo/sample.sif；全部识别字段均为示例/虚构，非真实识别结果。",
        "# token 为估算值（CJK 字符按 1.5、其余按 0.3 近似后向上取整），非真实 tokenizer。",
        "# 复现：python src/make_fastread_demo.py",
        "",
    ]
    OUT_BENCH.write_text(
        "\n".join(bench_header) + _body_without_cli_header(bench_stdout) + "\n",
        encoding="utf-8",
    )

    print(f"[make_fastread_demo] -> {OUT_EXAMPLES} ({len(OUT_EXAMPLES.read_bytes())}B)")
    print(f"[make_fastread_demo] -> {OUT_BENCH} ({len(OUT_BENCH.read_bytes())}B)")
    print(f"[make_fastread_demo] generated_at={generated_at} (shell date -Iseconds)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[FAIL] {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
