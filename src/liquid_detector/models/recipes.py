# -*- coding: utf-8 -*-
"""检测配方：颜色合格/不合格清单、目标高度与高度公差，以及判定规则。"""
from __future__ import annotations

import json
import math
import re
import sqlite3
from dataclasses import dataclass
from typing import Any, Iterable

from .errors import ValidationError
from .services import format_height, now_iso

JUDGEMENT_QUALIFIED = "合格"
JUDGEMENT_UNQUALIFIED = "不合格"
JUDGEMENT_UNJUDGED = "未判定"

_COLOR_SPLIT_RE = re.compile(r"[\n\r,，、;；]+")


@dataclass(frozen=True)
class Recipe:
    id: int
    name: str
    qualified_colors: tuple[str, ...]
    unqualified_colors: tuple[str, ...]
    target_height: float
    height_tolerance: float
    created_at: str = ""
    updated_at: str = ""

    @property
    def lower_limit(self) -> float:
        return self.target_height - self.height_tolerance

    @property
    def upper_limit(self) -> float:
        return self.target_height + self.height_tolerance


def _load_colors(raw: Any) -> tuple[str, ...]:
    if isinstance(raw, (list, tuple)):
        return tuple(str(item).strip() for item in raw if str(item).strip())
    if isinstance(raw, str) and raw.strip():
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                return tuple(str(item).strip() for item in data if str(item).strip())
        except (ValueError, TypeError):
            pass
    return ()


class RecipeRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    @staticmethod
    def _to_recipe(row: sqlite3.Row) -> Recipe:
        return Recipe(
            id=int(row["id"]),
            name=str(row["name"]),
            qualified_colors=_load_colors(row["qualified_colors"]),
            unqualified_colors=_load_colors(row["unqualified_colors"]),
            target_height=float(row["target_height"]),
            height_tolerance=float(row["height_tolerance"]),
            created_at=str(row["created_at"] or ""),
            updated_at=str(row["updated_at"] or ""),
        )

    def list_recipes(self) -> list[Recipe]:
        rows = self.conn.execute(
            "SELECT * FROM recipes ORDER BY name COLLATE NOCASE, id"
        ).fetchall()
        return [self._to_recipe(row) for row in rows]

    def get_by_id(self, recipe_id: int) -> Recipe | None:
        row = self.conn.execute(
            "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
        ).fetchone()
        return self._to_recipe(row) if row else None

    def get_by_name(self, name: str) -> Recipe | None:
        row = self.conn.execute(
            "SELECT * FROM recipes WHERE name = ? COLLATE NOCASE", (name,)
        ).fetchone()
        return self._to_recipe(row) if row else None

    def create(
        self,
        name: str,
        qualified_colors: tuple[str, ...],
        unqualified_colors: tuple[str, ...],
        target_height: float,
        height_tolerance: float,
    ) -> int:
        stamp = now_iso()
        cur = self.conn.execute(
            "INSERT INTO recipes(name, qualified_colors, unqualified_colors, "
            "target_height, height_tolerance, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                name,
                json.dumps(list(qualified_colors), ensure_ascii=False),
                json.dumps(list(unqualified_colors), ensure_ascii=False),
                target_height,
                height_tolerance,
                stamp,
                stamp,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def update(
        self,
        recipe_id: int,
        name: str,
        qualified_colors: tuple[str, ...],
        unqualified_colors: tuple[str, ...],
        target_height: float,
        height_tolerance: float,
    ) -> bool:
        cur = self.conn.execute(
            "UPDATE recipes SET name = ?, qualified_colors = ?, unqualified_colors = ?, "
            "target_height = ?, height_tolerance = ?, updated_at = ? WHERE id = ?",
            (
                name,
                json.dumps(list(qualified_colors), ensure_ascii=False),
                json.dumps(list(unqualified_colors), ensure_ascii=False),
                target_height,
                height_tolerance,
                now_iso(),
                recipe_id,
            ),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def delete(self, recipe_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
        self.conn.commit()
        return cur.rowcount > 0


def _number(value: Any, label: str) -> float:
    if isinstance(value, bool):
        raise ValidationError(f"{label}必须是数字。")
    if isinstance(value, str):
        value = value.strip()
        if not value:
            raise ValidationError(f"{label}不能为空。")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{label}必须是数字。") from exc
    if not math.isfinite(number) or number < 0:
        raise ValidationError(f"{label}必须是非负数字。")
    return number


def _colors(value: Any, label: str, required: bool = False) -> tuple[str, ...]:
    if value is None:
        items: Iterable[Any] = ()
    elif isinstance(value, str):
        items = _COLOR_SPLIT_RE.split(value)
    else:
        items = value
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        text = str(item).strip()
        if not text:
            continue
        if len(text) > 40:
            raise ValidationError(f"{label}中的颜色名称过长（最多 40 个字符）。")
        key = text.casefold()
        if key not in seen:
            seen.add(key)
            result.append(text)
    if required and not result:
        raise ValidationError(f"请至少填写一个{label}。")
    return tuple(result)


class RecipeService:
    def __init__(self, repo: RecipeRepository):
        self.repo = repo

    def list_recipes(self) -> list[Recipe]:
        return self.repo.list_recipes()

    def get_by_id(self, recipe_id: int) -> Recipe | None:
        return self.repo.get_by_id(recipe_id)

    def get_by_name(self, name: str) -> Recipe | None:
        return self.repo.get_by_name((name or "").strip())

    def _validated_fields(
        self,
        name: str,
        qualified_colors: Any,
        unqualified_colors: Any,
        target_height: Any,
        height_tolerance: Any,
        recipe_id: int | None = None,
    ) -> dict[str, Any]:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValidationError("配方名称不能为空。")
        if len(clean_name) > 40:
            raise ValidationError("配方名称不能超过 40 个字符。")
        existing = self.repo.get_by_name(clean_name)
        if existing is not None and existing.id != recipe_id:
            raise ValidationError(f"配方名称“{clean_name}”已存在。")

        good = _colors(qualified_colors, "合格颜色", required=True)
        bad = _colors(unqualified_colors, "不合格颜色")
        overlap = {c.casefold() for c in good} & {c.casefold() for c in bad}
        if overlap:
            names = "、".join(c for c in good if c.casefold() in overlap)
            raise ValidationError(f"颜色不能同时出现在合格和不合格清单中：{names}。")

        target = _number(target_height, "目标高度")
        tolerance = _number(height_tolerance, "高度公差")
        if tolerance > target:
            raise ValidationError("高度公差不能大于目标高度。")
        return {
            "name": clean_name,
            "qualified_colors": good,
            "unqualified_colors": bad,
            "target_height": target,
            "height_tolerance": tolerance,
        }

    def create(
        self,
        name: str,
        qualified_colors: Any,
        unqualified_colors: Any,
        target_height: Any,
        height_tolerance: Any,
    ) -> Recipe:
        fields = self._validated_fields(
            name, qualified_colors, unqualified_colors, target_height, height_tolerance
        )
        recipe_id = self.repo.create(**fields)
        created = self.repo.get_by_id(recipe_id)
        if created is None:  # pragma: no cover - 数据库异常
            raise ValidationError("创建配方失败。")
        return created

    def update(
        self,
        recipe_id: int,
        name: str,
        qualified_colors: Any,
        unqualified_colors: Any,
        target_height: Any,
        height_tolerance: Any,
    ) -> Recipe:
        if self.repo.get_by_id(recipe_id) is None:
            raise ValidationError("配方不存在。")
        fields = self._validated_fields(
            name,
            qualified_colors,
            unqualified_colors,
            target_height,
            height_tolerance,
            recipe_id=recipe_id,
        )
        self.repo.update(recipe_id, **fields)
        updated = self.repo.get_by_id(recipe_id)
        if updated is None:  # pragma: no cover
            raise ValidationError("配方不存在。")
        return updated

    def delete(self, recipe_id: int) -> None:
        if self.repo.get_by_id(recipe_id) is None:
            raise ValidationError("配方不存在。")
        self.repo.delete(recipe_id)


def evaluate_recipe(
    recipe: Recipe | None,
    height: float,
    color: str,
    algorithm_status: str,
) -> tuple[str, str]:
    """按配方判定：算法状态正常 + 颜色合格 + 高度在目标±公差内 => 合格。

    未选择配方时返回 ("", "")（界面显示“未判定”）。
    """
    if recipe is None:
        return "", ""
    reasons: list[str] = []
    if algorithm_status != "正常":
        reasons.append("算法状态异常")
    color_key = (color or "").strip().casefold()
    good = {item.casefold() for item in recipe.qualified_colors}
    bad = {item.casefold() for item in recipe.unqualified_colors}
    if color_key in bad:
        reasons.append("颜色不合格")
    elif color_key not in good:
        reasons.append("颜色不在合格清单中")
    if (
        height < recipe.lower_limit - 1e-9
        or height > recipe.upper_limit + 1e-9
    ):
        reasons.append(
            f"高度超出公差（合格范围 {format_height(recipe.lower_limit)}"
            f" ~ {format_height(recipe.upper_limit)}）"
        )
    if reasons:
        return JUDGEMENT_UNQUALIFIED, "；".join(reasons)
    return JUDGEMENT_QUALIFIED, ""


def recipe_to_display(recipe: Recipe) -> dict[str, Any]:
    """把 Recipe 转成界面用的简单字典（View 不依赖 Model 内部类）。"""
    return {
        "id": recipe.id,
        "name": recipe.name,
        "qualified_colors": list(recipe.qualified_colors),
        "unqualified_colors": list(recipe.unqualified_colors),
        "target_height": recipe.target_height,
        "height_tolerance": recipe.height_tolerance,
        "lower_limit": recipe.lower_limit,
        "upper_limit": recipe.upper_limit,
        "created_at": recipe.created_at,
        "updated_at": recipe.updated_at,
    }
