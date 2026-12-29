# -*- coding: utf-8 -*-
"""生成随 EXE 打包的构建元数据（build_info.json）。"""
from __future__ import annotations

import json
import platform
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from liquid_detector import __version__  # noqa: E402


def main() -> int:
    out = SRC / "liquid_detector" / "build_info.json"
    info = {
        "version": __version__,
        "build_datetime": datetime.now().isoformat(timespec="seconds"),
        "build_platform": platform.platform(),
        "python_version": platform.python_version(),
    }
    out.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"build info written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
