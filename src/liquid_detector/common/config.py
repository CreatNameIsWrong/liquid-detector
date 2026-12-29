# -*- coding: utf-8 -*-
"""路径与常量。

可写数据（SQLite、配置、日志）优先放在用户数据目录；若 %LOCALAPPDATA% /
%APPDATA% 不可写（受限环境），自动回退到程序所在目录或用户文档目录下的
“液体检测软件数据”文件夹。绝不写入 PyInstaller 的只读解包目录。
只读资源（.ui 等）在源码态从 src 读取、冻结态从 _MEIPASS 读取。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

APP_TITLE = "液体检测软件"
APP_ID = "local.liquid_detector.app"
APP_VERSION = "1.0.0"
FROZEN = bool(getattr(sys, "frozen", False))

_HOME_CACHE_KEY: tuple[str, ...] | None = None
_HOME_CACHE_VALUE: Path | None = None


def _is_writable(directory: Path) -> bool:
    """尝试创建目录并写/删探针文件，判断是否真正可写。"""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / f".write_test_{os.getpid()}"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _candidate_homes():
    local = os.environ.get("LOCALAPPDATA", "").strip()
    if local:
        yield Path(local) / APP_TITLE
    else:
        yield Path.home() / "AppData" / "Local" / APP_TITLE
    roaming = os.environ.get("APPDATA", "").strip()
    if roaming:
        yield Path(roaming) / APP_TITLE
    if FROZEN:
        # 免解压便携版/单文件版：程序自身目录（用户通常有写权限）
        yield Path(sys.executable).resolve().parent / f"{APP_TITLE}数据"
    else:
        # 源码运行：项目根目录
        yield Path(__file__).resolve().parents[3] / f"{APP_TITLE}数据"
    yield Path.home() / "Documents" / f"{APP_TITLE}数据"
    yield Path.home() / f"{APP_TITLE}数据"
    yield Path(tempfile.gettempdir()) / f"{APP_TITLE}数据"


def get_app_home() -> Path:
    """用户可写数据根目录。

    1. 显式环境变量 LIQUID_DETECTOR_HOME（测试/部署可重定向）；
    2. %LOCALAPPDATA%\\液体检测软件；
    3. %APPDATA%\\液体检测软件；
    4. 程序目录（冻结态）或项目目录（源码态）下的“液体检测软件数据”；
    5. 文档目录/用户目录/系统临时目录下的“液体检测软件数据”。
    自动选择第一个实际可创建、可写入的目录，避免受限环境下启动即因权限崩溃。
    """
    global _HOME_CACHE_KEY, _HOME_CACHE_VALUE
    override = os.environ.get("LIQUID_DETECTOR_HOME", "").strip()
    if override:
        return Path(override).expanduser()

    key = (
        os.environ.get("LOCALAPPDATA", "").strip(),
        os.environ.get("APPDATA", "").strip(),
        str(sys.executable) if FROZEN else "source",
        APP_TITLE,
    )
    if _HOME_CACHE_KEY == key and _HOME_CACHE_VALUE is not None:
        return _HOME_CACHE_VALUE

    failures: list[str] = []
    for candidate in _candidate_homes():
        if _is_writable(candidate):
            _HOME_CACHE_KEY = key
            _HOME_CACHE_VALUE = candidate
            return candidate
        failures.append(str(candidate))
    raise PermissionError(
        "没有可写的数据目录，已尝试：" + "；".join(failures)
    )


def data_dir() -> Path:
    return get_app_home() / "data"


def log_dir() -> Path:
    return get_app_home() / "logs"


def config_file() -> Path:
    return get_app_home() / "config.json"


def db_path() -> Path:
    return data_dir() / "app.db"


if FROZEN:
    # PyInstaller 解包目录：只读资源（--add-data 的目标路径相对于这里）
    RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
else:
    # src/ 目录；.ui 实际位于 src/liquid_detector/views/ui
    RESOURCE_ROOT = Path(__file__).resolve().parents[2]


def resource_path(rel: str) -> Path:
    """只读资源绝对路径。"""
    return RESOURCE_ROOT / rel


def ui_path(filename: str) -> Path:
    """界面 .ui 文件绝对路径（唯一界面载体）。"""
    return resource_path(f"liquid_detector/views/ui/{filename}")


def build_info_path() -> Path:
    return resource_path("liquid_detector/build_info.json")
