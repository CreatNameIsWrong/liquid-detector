# -*- coding: utf-8 -*-
"""独立运行模拟算法服务（用于远程 HTTP 模式联调）。

示例：python scripts/mock_algorithm_server.py --port 8000
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from liquid_detector.models.mock_service import MockAlgorithmServer  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="液体检测软件 - 模拟算法 HTTP 服务")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = MockAlgorithmServer(host=args.host, port=args.port)
    url = server.start()
    print(f"模拟算法服务已启动：{url}")
    print(f"检测接口：{url}/api/v1/detect   健康检查：{url}/health")
    print("按 Ctrl+C 停止。")
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n正在停止…")
    finally:
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
