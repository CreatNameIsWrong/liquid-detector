# -*- coding: utf-8 -*-
"""图像源抽象与实现：本地文件夹、模拟工业相机、真实相机适配器预留。"""
from __future__ import annotations

import io
import logging
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from PIL import Image, ImageDraw, ImageFont

from .errors import ImageSourceError

log = logging.getLogger(__name__)

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp")


@dataclass(frozen=True)
class ImageFrame:
    jpeg_bytes: bytes
    width: int
    height: int
    source: str
    origin: str = ""


class ImageSource(Protocol):
    def capture(self) -> ImageFrame | None:
        """尝试抓取一帧；暂时没有图像时返回 None。"""
        ...


class FolderImageSource:
    """从本地文件夹读取图片。

    - 每次选择修改时间最早、文件名最小的支持格式图片；
    - 读取后把原文件移到 processed/；损坏图片移到 failed/；
    - 没有可读图片时返回 None，由上层按 10ms 间隔重试。
    """

    def __init__(
        self,
        folder: str | Path,
        processed_dir_name: str = "processed",
        failed_dir_name: str = "failed",
        extensions: tuple[str, ...] = IMAGE_EXTENSIONS,
    ):
        self.folder = Path(folder).expanduser()
        self.processed_dir_name = processed_dir_name
        self.failed_dir_name = failed_dir_name
        self.extensions = tuple(ext.lower() for ext in extensions)

    def _move_to(self, path: Path, subdir: str) -> None:
        target_dir = self.folder / subdir
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / path.name
        if target.exists():
            target = target_dir / f"{path.stem}_{time.time_ns()}{path.suffix}"
        shutil.move(str(path), str(target))

    def capture(self) -> ImageFrame | None:
        if not self.folder.is_dir():
            return None
        candidates: list[tuple[int, str, Path]] = []
        try:
            for entry in self.folder.iterdir():
                if not entry.is_file() or entry.suffix.lower() not in self.extensions:
                    continue
                try:
                    st = entry.stat()
                except OSError:
                    continue
                candidates.append((st.st_mtime_ns, entry.name, entry))
        except OSError as exc:
            log.warning("扫描图片文件夹失败：%s", exc)
            return None
        if not candidates:
            return None
        candidates.sort(key=lambda item: (item[0], item[1]))

        for _, _, path in candidates:
            try:
                with Image.open(path) as image:
                    image.load()
                    rgb = image.convert("RGB")
                    width, height = rgb.size
                    buf = io.BytesIO()
                    rgb.save(buf, format="JPEG", quality=92)
                jpeg_bytes = buf.getvalue()
            except Exception as exc:  # noqa: BLE001 - 损坏图片不应阻塞整个目录
                log.warning("读取图片失败，移入 failed：%s (%s)", path, exc)
                try:
                    self._move_to(path, self.failed_dir_name)
                except Exception as move_exc:  # noqa: BLE001
                    log.error("移动损坏图片失败：%s", move_exc)
                continue
            origin = str(path)
            try:
                self._move_to(path, self.processed_dir_name)
            except Exception as exc:  # noqa: BLE001
                log.error("移动已读取图片失败（原文件保留）：%s (%s)", origin, exc)
            return ImageFrame(
                jpeg_bytes=jpeg_bytes,
                width=width,
                height=height,
                source="folder",
                origin=origin,
            )
        return None


class MockCameraSource:
    """模拟海康 MV-CS016-10GC（1440×1080 彩色、单帧抓取）的工业相机源。"""

    LIQUID_COLORS = ("#38bdf8", "#fbbf24", "#34d399", "#f472b6", "#a78bfa")

    def __init__(self, width: int = 1440, height: int = 1080, jpeg_quality: int = 90):
        self.width = int(width)
        self.height = int(height)
        self.jpeg_quality = int(jpeg_quality)
        self._counter = 0
        self._lock = threading.Lock()
        self._title_font = self._load_font(40, bold=True)
        self._text_font = self._load_font(28)
        self._small_font = self._load_font(22)

    @staticmethod
    def _load_font(size: int, bold: bool = False):
        candidates = (
            Path("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"),
            Path("C:/Windows/Fonts/simhei.ttf"),
        )
        for candidate in candidates:
            try:
                if candidate.exists():
                    return ImageFont.truetype(str(candidate), size=size)
            except Exception:
                continue
        try:
            return ImageFont.load_default(size=size)
        except Exception:
            return ImageFont.load_default()

    def capture(self) -> ImageFrame | None:
        with self._lock:
            self._counter += 1
            index = self._counter
        w, h = self.width, self.height
        image = Image.new("RGB", (w, h), "#e8eef5")
        draw = ImageDraw.Draw(image)

        # 背景与台面
        draw.rectangle((0, int(h * 0.72), w, h), fill="#cbd5e1")
        draw.rectangle((0, int(h * 0.72), w, int(h * 0.725)), fill="#94a3b8")
        # 顶部标题
        draw.text((60, 40), "模拟工业相机  ·  单帧抓取", font=self._title_font, fill="#0f172a")
        draw.text(
            (60, 100),
            "MV-CS016-10GC  |  1440 × 1080  |  JPG",
            font=self._small_font,
            fill="#475569",
        )

        # 容器与液柱
        color = self.LIQUID_COLORS[(index - 1) % len(self.LIQUID_COLORS)]
        level = 0.36 + 0.1 * ((index - 1) % 5)
        left, right = int(w * 0.30), int(w * 0.56)
        top, bottom = int(h * 0.22), int(h * 0.76)
        inner_left, inner_right = left + 10, right - 10
        liquid_top = int(bottom - (bottom - top) * level)
        draw.rounded_rectangle(
            (left, top, right, bottom), radius=22, fill="#f8fafc", outline="#334155", width=8
        )
        draw.rounded_rectangle(
            (inner_left, liquid_top, inner_right, bottom - 12),
            radius=14,
            fill=color,
        )
        draw.line((inner_left, liquid_top, inner_right, liquid_top), fill="#ffffff", width=5)
        # 刻度
        for tick in range(6):
            y = int(bottom - 30 - tick * (bottom - top - 50) / 5)
            draw.line((right + 18, y, right + 54, y), fill="#334155", width=4)
            draw.text(
                (right + 64, y - 16),
                f"{tick * 20} mm",
                font=self._small_font,
                fill="#334155",
            )
        # 右侧状态卡
        draw.rounded_rectangle(
            (int(w * 0.67), int(h * 0.27), int(w * 0.93), int(h * 0.57)),
            radius=20,
            fill="#ffffff",
            outline="#94a3b8",
            width=3,
        )
        draw.text((int(w * 0.70), int(h * 0.32)), "液 体 检 测", font=self._text_font, fill="#0f172a")
        draw.text((int(w * 0.70), int(h * 0.40)), f"第 {index} 帧", font=self._text_font, fill="#2563eb")
        draw.text(
            (int(w * 0.70), int(h * 0.48)),
            time.strftime("%Y-%m-%d %H:%M:%S"),
            font=self._small_font,
            fill="#64748b",
        )
        draw.text(
            (60, int(h * 0.90)),
            "本图像由内置模拟相机生成，仅用于演示与测试",
            font=self._small_font,
            fill="#475569",
        )

        buf = io.BytesIO()
        image.save(buf, format="JPEG", quality=self.jpeg_quality)
        return ImageFrame(
            jpeg_bytes=buf.getvalue(),
            width=w,
            height=h,
            source="mock_camera",
            origin=f"mock://frame/{index}",
        )


class HikrobotCameraSource:
    """真实海康 MV-CS016-10GC（GigE）相机适配器预留。

    真机接入需要：安装海康机器人 MVS SDK、配置相机 IP/网卡，并基于 MVS
    Python 包或 GenICam/GigE Vision 打开设备、单帧取图。本期没有硬件与 SDK，
    因此不提供未经实测的采集实现；请使用 MockCameraSource 或 FolderImageSource。
    """

    def __init__(self, *args, **kwargs):
        raise ImageSourceError(
            "真实工业相机适配器尚未接入；本期请使用“模拟工业相机”或“本地文件夹”。"
        )

    def capture(self) -> ImageFrame | None:  # pragma: no cover - 预留接口
        raise ImageSourceError("真实工业相机适配器尚未接入。")
