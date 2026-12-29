# -*- coding: utf-8 -*-
"""生成液体检测软件的窗口/EXE 图标（Pillow，多尺寸 ICO）。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = PROJECT_ROOT / "src" / "liquid_detector" / "assets"


def main() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    size = 256
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 248, 248), radius=52, fill=(37, 99, 235, 255))
    # 白色水滴：上方尖角 + 下方圆形水体
    draw.polygon([(128, 34), (82, 140), (174, 140)], fill=(255, 255, 255, 255))
    draw.ellipse((62, 102, 194, 234), fill=(255, 255, 255, 255))
    # 高光
    draw.ellipse((94, 150, 124, 200), fill=(191, 219, 254, 255))
    # 底座小弧线
    draw.arc((84, 190, 172, 238), start=20, end=160, fill=(37, 99, 235, 255), width=8)
    icon_path = ASSET_DIR / "app.ico"
    image.save(
        icon_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)],
    )
    png_path = PROJECT_ROOT / "docs" / "app_icon.png"
    png_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(png_path, format="PNG")
    print(f"icon written: {icon_path}")
    print(f"preview written: {png_path}")


if __name__ == "__main__":
    main()
