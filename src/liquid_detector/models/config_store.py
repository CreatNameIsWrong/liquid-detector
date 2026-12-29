# -*- coding: utf-8 -*-
"""应用设置：用户数据目录下的 config.json，原子写入。"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlparse

from ..common.config import config_file
from .errors import SettingsError

log = logging.getLogger(__name__)

SOURCE_TYPES = {"mock_camera", "folder"}
ALGORITHM_MODES = {"mock", "remote"}


@dataclass
class AppSettings:
    # 默认使用模拟相机，首次启动即可演示完整流程；可在设置中切换本地文件夹
    source_type: str = "mock_camera"
    folder_path: str = ""
    algorithm_mode: str = "mock"
    service_url: str = "http://127.0.0.1:8000"
    api_key: str = ""

    def normalized(self) -> "AppSettings":
        return AppSettings(
            source_type=str(self.source_type).strip(),
            folder_path=str(self.folder_path).strip(),
            algorithm_mode=str(self.algorithm_mode).strip(),
            service_url=str(self.service_url).strip(),
            api_key=str(self.api_key).strip(),
        )

    def validate(self) -> "AppSettings":
        """保存/使用前的严格校验，返回规范化副本。"""
        s = self.normalized()
        if s.source_type not in SOURCE_TYPES:
            raise SettingsError("图像源设置无效。")
        if s.source_type == "folder":
            if not s.folder_path:
                raise SettingsError("请选择本地文件夹路径。")
            folder = Path(s.folder_path).expanduser()
            if not folder.is_dir():
                raise SettingsError(f"本地文件夹不存在或不是目录：\n{s.folder_path}")
            s.folder_path = str(folder)
        if s.algorithm_mode not in ALGORITHM_MODES:
            raise SettingsError("算法服务模式设置无效。")
        if s.algorithm_mode == "remote":
            parsed = urlparse(s.service_url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise SettingsError(
                    "远程服务地址无效，请使用 http:// 或 https:// 开头的完整地址。"
                )
        if len(s.api_key) > 512:
            raise SettingsError("API Key 过长。")
        return s


class ConfigStore:
    def __init__(self, path: str | Path | None = None):
        self._path = Path(path) if path is not None else None

    @property
    def path(self) -> Path:
        return self._path if self._path is not None else config_file()

    def load(self) -> AppSettings:
        path = self.path
        if not path.exists():
            return AppSettings()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("config root is not an object")
        except Exception as exc:  # noqa: BLE001 - 配置损坏时回退默认值
            log.warning("读取设置失败，使用默认设置：%s", exc)
            return AppSettings()
        defaults = asdict(AppSettings())
        values: dict[str, str] = {}
        for key, default in defaults.items():
            value = raw.get(key, default)
            values[key] = value if isinstance(value, str) else default
        s = AppSettings(**values)
        if s.source_type not in SOURCE_TYPES:
            s.source_type = defaults["source_type"]
        if s.algorithm_mode not in ALGORITHM_MODES:
            s.algorithm_mode = defaults["algorithm_mode"]
        return s

    def save(self, settings: AppSettings) -> None:
        validated = settings.validate()
        path = self.path
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(
            json.dumps(asdict(validated), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(path)
