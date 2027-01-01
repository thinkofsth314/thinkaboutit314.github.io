"""Launch the MathScribe Gradio demo.

Usage (from the project root, inside the activated virtual environment):
    python app.py
    python app.py --profile math170 --port 7861 --no-browser
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from mathassistant.taxonomy import PROFILES, default_ui_profile, model_directory  # noqa: E402
from mathassistant.ui import create_app  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="MathScribe · 手写数学符号识别工作台")
    parser.add_argument("--host", default=os.environ.get("MATHSCRIBE_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("MATHSCRIBE_PORT", "7860")))
    parser.add_argument("--profile", choices=list(PROFILES), default=os.environ.get("MATHSCRIBE_PROFILE", default_ui_profile(ROOT)))
    parser.add_argument("--models-dir", default=os.environ.get("MATHSCRIBE_MODELS_DIR"))
    parser.add_argument("--cases-dir", default=os.environ.get("MATHSCRIBE_CASES_DIR", str(ROOT / "artifacts" / "test_runs")))
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    parser.add_argument("--share", action="store_true", help="生成临时公网演示链接（默认关闭，避免上传测试图片）")
    args = parser.parse_args()
    if args.models_dir is None:
        args.models_dir = str(model_directory(ROOT, args.profile))

    demo = create_app(models_dir=args.models_dir, cases_dir=args.cases_dir, profile=args.profile)
    launch_kwargs = dict(
        server_name=args.host,
        server_port=args.port,
        share=args.share,
        inbrowser=not args.no_browser,
        show_error=True,
    )
    # Gradio 6 accepts appearance arguments at launch time.
    for attr, key in (("_mathscribe_css", "css"), ("_mathscribe_theme", "theme")):
        if hasattr(demo, attr):
            launch_kwargs[key] = getattr(demo, attr)
    print(f"\n数迹 MathScribe 已启动：http://{args.host}:{args.port}\n类别配置：{args.profile}；模型目录：{args.models_dir}\n按 Ctrl+C 停止。\n")
    demo.queue(default_concurrency_limit=1).launch(**launch_kwargs)


if __name__ == "__main__":
    main()
