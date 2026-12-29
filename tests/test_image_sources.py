# -*- coding: utf-8 -*-
from __future__ import annotations

import io
import os

import pytest
from PIL import Image

from liquid_detector.models.errors import ImageSourceError
from liquid_detector.models.image_sources import (
    FolderImageSource,
    HikrobotCameraSource,
    MockCameraSource,
)


def _make_image(path, color="red", size=(64, 48)):
    Image.new("RGB", size, color).save(path)


def test_missing_or_empty_folder_returns_none(tmp_path):
    assert FolderImageSource(tmp_path / "missing").capture() is None
    assert FolderImageSource(tmp_path).capture() is None
    (tmp_path / "readme.txt").write_text("ignore me", encoding="utf-8")
    assert FolderImageSource(tmp_path).capture() is None


def test_folder_picks_oldest_archives_and_returns_jpeg(tmp_path):
    first = tmp_path / "a.jpg"
    second = tmp_path / "b.png"
    _make_image(first, "red", (80, 60))
    _make_image(second, "blue", (100, 50))
    os.utime(first, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
    os.utime(second, ns=(2_000_000_000_000_000_000, 2_000_000_000_000_000_000))
    source = FolderImageSource(tmp_path)

    frame = source.capture()
    assert frame is not None
    assert frame.origin == str(first)
    assert frame.source == "folder"
    assert (frame.width, frame.height) == (80, 60)
    with Image.open(io.BytesIO(frame.jpeg_bytes)) as img:
        assert img.format == "JPEG" and img.size == (80, 60)
    assert not first.exists()
    assert (tmp_path / "processed" / "a.jpg").exists()

    frame2 = source.capture()
    assert frame2 is not None and frame2.origin == str(second)
    assert (frame2.width, frame2.height) == (100, 50)
    assert (tmp_path / "processed" / "b.png").exists()
    assert source.capture() is None


def test_folder_skips_corrupt_file_to_failed(tmp_path):
    bad = tmp_path / "bad.jpg"
    good = tmp_path / "good.jpg"
    bad.write_bytes(b"this is not an image")
    _make_image(good, "green", (30, 20))
    os.utime(bad, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
    os.utime(good, ns=(2_000_000_000_000_000_000, 2_000_000_000_000_000_000))
    frame = FolderImageSource(tmp_path).capture()
    assert frame is not None and frame.origin == str(good)
    assert (tmp_path / "failed" / "bad.jpg").exists()
    assert (tmp_path / "processed" / "good.jpg").exists()


def test_archive_name_collision_is_handled(tmp_path):
    processed = tmp_path / "processed"
    processed.mkdir()
    (processed / "same.jpg").write_bytes(b"old")
    src = tmp_path / "same.jpg"
    _make_image(src, "red")
    frame = FolderImageSource(tmp_path).capture()
    assert frame is not None
    assert (processed / "same.jpg").read_bytes() == b"old"
    assert len(list(processed.glob("same_*.jpg"))) == 1


def test_mock_camera_generates_expected_jpeg():
    cam = MockCameraSource()
    frame1 = cam.capture()
    frame2 = cam.capture()
    assert frame1 is not None and frame2 is not None
    assert (frame1.width, frame1.height) == (1440, 1080)
    assert frame1.source == "mock_camera"
    assert frame1.origin == "mock://frame/1"
    assert frame2.origin == "mock://frame/2"
    assert frame1.jpeg_bytes.startswith(b"\xff\xd8")
    assert frame1.jpeg_bytes != frame2.jpeg_bytes
    with Image.open(io.BytesIO(frame1.jpeg_bytes)) as img:
        assert img.format == "JPEG" and img.size == (1440, 1080)


def test_real_camera_placeholder_is_explicit():
    with pytest.raises(ImageSourceError, match="尚未接入"):
        HikrobotCameraSource()
