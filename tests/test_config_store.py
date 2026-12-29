# -*- coding: utf-8 -*-
from __future__ import annotations

import json

import pytest

from liquid_detector.models.config_store import AppSettings, ConfigStore
from liquid_detector.models.errors import SettingsError


def test_default_and_roundtrip(tmp_path):
    store = ConfigStore(tmp_path / "cfg" / "config.json")
    defaults = store.load()
    assert defaults == AppSettings()
    img_dir = tmp_path / "images"
    img_dir.mkdir()
    settings = AppSettings(
        source_type="folder",
        folder_path=str(img_dir),
        algorithm_mode="remote",
        service_url="http://192.168.1.20:8000",
        api_key="secret",
    )
    store.save(settings)
    loaded = store.load()
    assert loaded == settings
    raw = json.loads(store.path.read_text(encoding="utf-8"))
    assert raw["service_url"] == "http://192.168.1.20:8000"


def test_validation_errors(tmp_path):
    img_dir = tmp_path / "images"
    img_dir.mkdir()
    with pytest.raises(SettingsError, match="文件夹路径"):
        AppSettings(source_type="folder", folder_path="").validate()
    with pytest.raises(SettingsError, match="不存在"):
        AppSettings(source_type="folder", folder_path=str(tmp_path / "missing")).validate()
    with pytest.raises(SettingsError, match="地址无效"):
        AppSettings(algorithm_mode="remote", service_url="ftp://x").validate()
    with pytest.raises(SettingsError, match="地址无效"):
        AppSettings(algorithm_mode="remote", service_url="not a url").validate()
    with pytest.raises(SettingsError):
        AppSettings(source_type="unknown").validate()
    normalized = AppSettings(
        source_type="folder", folder_path=f"  {img_dir}  "
    ).validate()
    assert normalized.folder_path == str(img_dir)


def test_corrupt_config_falls_back_to_default(tmp_path):
    store = ConfigStore(tmp_path / "config.json")
    store.path.write_text("{broken json", encoding="utf-8")
    assert store.load() == AppSettings()
    store.path.write_text('{"source_type": "bad", "algorithm_mode": 5}', encoding="utf-8")
    loaded = store.load()
    assert loaded.source_type == "mock_camera"
    assert loaded.algorithm_mode == "mock"
