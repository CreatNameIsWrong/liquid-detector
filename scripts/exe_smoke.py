# -*- coding: utf-8 -*-
"""EXE 冒烟：启动 dist/液体检测软件.exe → 等待可见窗口出现 → WM_CLOSE 优雅退出。

仅使用标准库；ctypes 调用 Win32 API 时显式声明 argtypes/restype。
"""
from __future__ import annotations

import ctypes
import argparse
import os
import shutil
import subprocess
import sys
import time
import uuid
from ctypes import wintypes
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXE_NAME = "液体检测软件.exe"
WM_CLOSE = 0x0010


def find_visible_window(pid: int) -> tuple[int, str] | None:
    """枚举顶层窗口，返回属于目标 pid 的可见非空标题窗口 (hwnd, title)。"""
    if sys.platform != "win32":
        return None
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [enum_proc_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    ]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    found: list[tuple[int, str]] = []

    @enum_proc_type
    def callback(hwnd, _lparam):
        window_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
        if window_pid.value == pid and user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buffer = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buffer, length + 1)
                title = buffer.value
                if title and title.strip().lower() not in ("tk", "default"):
                    found.append((int(hwnd), title))
                    return False
        return True

    user32.EnumWindows(callback, 0)
    return found[0] if found else None


def post_close(hwnd: int) -> bool:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.PostMessageW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    ]
    user32.PostMessageW.restype = wintypes.BOOL
    return bool(user32.PostMessageW(hwnd, WM_CLOSE, 0, 0))


def main() -> int:
    parser = argparse.ArgumentParser(description="液体检测软件 EXE 启动/退出冒烟")
    parser.add_argument(
        "--exe",
        default=str(PROJECT_ROOT / "dist" / EXE_NAME),
        help="要验证的 EXE 路径（默认 dist\\液体检测软件.exe）",
    )
    parser.add_argument(
        "--default-home",
        action="store_true",
        help="不设置 LIQUID_DETECTOR_HOME，验证自动选择可写数据目录（如 EXE 目录下的 液体检测软件数据）",
    )
    args = parser.parse_args()
    if sys.platform != "win32":
        print("EXE 冒烟仅在 Windows 上执行。")
        return 0
    exe = Path(args.exe)
    if not exe.exists():
        print(f"[FAIL] 找不到 EXE：{exe}")
        return 1
    home = PROJECT_ROOT / ".tmp" / f"exe-smoke-{uuid.uuid4().hex[:8]}"
    home.mkdir(parents=True, exist_ok=True)
    # PyInstaller onefile 会把运行库解包到 TEMP/TMP。当前受限终端的部分环境下
    # 默认临时目录不可写，这里改用本次冒烟专用的可写目录（仍由程序自动清理）。
    extract_dir = home / "runtime-tmp"
    extract_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if args.default_home:
        env.pop("LIQUID_DETECTOR_HOME", None)
        logfile = exe.resolve().parent / "液体检测软件数据" / "logs" / "app.log"
    else:
        env["LIQUID_DETECTOR_HOME"] = str(home)
        logfile = home / "logs" / "app.log"
    env["TEMP"] = str(extract_dir)
    env["TMP"] = str(extract_dir)
    env["TMPDIR"] = str(extract_dir)
    proc: subprocess.Popen | None = None
    ok = False
    try:
        print(f"启动 EXE：{exe}")
        proc = subprocess.Popen([str(exe)], cwd=str(exe.parent), env=env)
        deadline = time.monotonic() + 60.0
        window: tuple[int, str] | None = None
        log_ready = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                print(f"[FAIL] EXE 启动即退出，退出码={proc.returncode}")
                break
            if not log_ready and logfile.exists():
                text = logfile.read_text(encoding="utf-8", errors="replace")
                log_ready = "应用启动完成" in text and "登录界面已显示" in text
            window = find_visible_window(proc.pid)
            if window is not None and log_ready:
                break
            time.sleep(0.25)

        if window is None:
            print("[FAIL] 未探测到可见窗口")
            if logfile.exists():
                print(logfile.read_text(encoding="utf-8", errors="replace")[-2000:])
            return 1
        if not log_ready:
            print("[FAIL] 启动日志未出现“应用启动完成/登录界面已显示”")
            return 1
        print(f"[OK] 已探测到窗口：{window[1]}")

        if not post_close(window[0]):
            print("[FAIL] 发送 WM_CLOSE 失败")
            return 1
        try:
            return_code = proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            print("[FAIL] 等待优雅退出超时")
            return 1
        if return_code != 0:
            print(f"[FAIL] 退出码非 0：{return_code}")
            return 1
        text = logfile.read_text(encoding="utf-8", errors="replace")
        if "应用退出" not in text:
            print("[FAIL] 退出日志缺少“应用退出”")
            return 1
        print("[OK] WM_CLOSE 优雅退出，退出码 0")
        print("[OK] 启动/退出日志完整")
        ok = True
        return 0
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        if ok:
            shutil.rmtree(home, ignore_errors=True)
        else:
            print(f"保留日志目录以便排查：{home}")


if __name__ == "__main__":
    raise SystemExit(main())
