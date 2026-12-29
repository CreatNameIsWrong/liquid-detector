# -*- coding: utf-8 -*-
"""根据设置创建图像源与算法客户端。"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from .algorithm import HttpAlgorithmClient
from .config_store import AppSettings
from .errors import ConfigurationError
from .image_sources import FolderImageSource, ImageSource, MockCameraSource


def create_image_source(settings: AppSettings) -> ImageSource:
    if settings.source_type == "mock_camera":
        return MockCameraSource()
    if settings.source_type == "folder":
        if not settings.folder_path:
            raise ConfigurationError("请先在“设置”中选择本地文件夹。")
        folder = Path(settings.folder_path).expanduser()
        if not folder.is_dir():
            raise ConfigurationError("本地文件夹不存在，请到“设置”中重新选择。")
        return FolderImageSource(folder)
    raise ConfigurationError("图像源设置无效。")


def create_algorithm_client(
    settings: AppSettings,
    mock_base_url: str = "",
    timeout: float = 10.0,
) -> HttpAlgorithmClient:
    if settings.algorithm_mode == "mock":
        if not mock_base_url:
            raise ConfigurationError("内置模拟算法服务未启动，请重新打开软件或检查日志。")
        return HttpAlgorithmClient(mock_base_url, timeout=timeout)
    if settings.algorithm_mode == "remote":
        url = settings.service_url.strip()
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ConfigurationError("远程算法服务地址无效，请到“设置”中检查。")
        return HttpAlgorithmClient(url, api_key=settings.api_key, timeout=timeout)
    raise ConfigurationError("算法服务模式设置无效。")
