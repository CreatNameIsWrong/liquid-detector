# -*- coding: utf-8 -*-
from __future__ import annotations

import sqlite3

import pytest

from liquid_detector.models.db import init_db
from liquid_detector.models.errors import ValidationError
from liquid_detector.models.recipes import (
    JUDGEMENT_QUALIFIED,
    JUDGEMENT_UNQUALIFIED,
    RecipeRepository,
    RecipeService,
    evaluate_recipe,
)
from liquid_detector.models.repository import DetectionRepository


@pytest.fixture
def service(conn):
    return RecipeService(RecipeRepository(conn))


def _make(service, **overrides):
    data = {
        "name": "标准配方",
        "qualified_colors": ["无色", "淡黄色"],
        "unqualified_colors": ["红色"],
        "target_height": "20",
        "height_tolerance": "2",
    }
    data.update(overrides)
    return service.create(**data)


def test_recipe_crud_and_roundtrip(service):
    recipe = _make(service, name="  标准配方  ", qualified_colors=[" 无色 ", "淡黄色", "无色"])
    assert recipe.id > 0
    assert recipe.name == "标准配方"
    assert recipe.qualified_colors == ("无色", "淡黄色")
    assert recipe.unqualified_colors == ("红色",)
    assert recipe.target_height == 20.0
    assert recipe.height_tolerance == 2.0
    assert recipe.lower_limit == 18.0
    assert recipe.upper_limit == 22.0
    assert service.get_by_name("标准配方").id == recipe.id
    assert len(service.list_recipes()) == 1

    second = _make(service, name="第二种", qualified_colors="蓝色，绿色", unqualified_colors="")
    assert second.qualified_colors == ("蓝色", "绿色")
    assert second.unqualified_colors == ()

    updated = service.update(
        recipe.id,
        "标准配方（改）",
        ["无色", "淡黄色", "浅蓝色"],
        ["红色", "深黄色"],
        "25",
        "1.5",
    )
    assert updated.name == "标准配方（改）"
    assert updated.qualified_colors == ("无色", "淡黄色", "浅蓝色")
    assert updated.unqualified_colors == ("红色", "深黄色")
    assert updated.target_height == 25.0
    assert updated.height_tolerance == 1.5

    service.delete(second.id)
    assert service.get_by_id(second.id) is None
    assert [r.id for r in service.list_recipes()] == [recipe.id]
    with pytest.raises(ValidationError, match="不存在"):
        service.update(99999, "x", ["无色"], [], 10, 1)
    with pytest.raises(ValidationError, match="不存在"):
        service.delete(99999)


def test_recipe_validation(service):
    with pytest.raises(ValidationError, match="名称"):
        service.create("", ["无色"], ["红色"], 20, 2)
    with pytest.raises(ValidationError, match="至少填写一个合格颜色"):
        service.create("A", [], ["红色"], 20, 2)
    with pytest.raises(ValidationError, match="不能同时出现"):
        service.create("A", ["无色", "红色"], ["红色"], 20, 2)
    with pytest.raises(ValidationError, match="目标高度"):
        service.create("A", ["无色"], [], "abc", 2)
    with pytest.raises(ValidationError, match="目标高度"):
        service.create("A", ["无色"], [], -1, 2)
    with pytest.raises(ValidationError, match="高度公差"):
        service.create("A", ["无色"], [], 20, "abc")
    with pytest.raises(ValidationError, match="高度公差"):
        service.create("A", ["无色"], [], 20, -1)
    with pytest.raises(ValidationError, match="不能大于"):
        service.create("A", ["无色"], [], 10, 11)
    _make(service, name="Unique")
    with pytest.raises(ValidationError, match="已存在"):
        _make(service, name="unique")
    with pytest.raises(ValidationError, match="40"):
        service.create("x" * 41, ["无色"], [], 20, 2)


def test_evaluate_recipe_all_rules(service):
    recipe = _make(service, qualified_colors=["无色", "淡黄色", "Red"], target_height=20, height_tolerance=2)
    assert evaluate_recipe(recipe, 20.0, "无色", "正常") == (JUDGEMENT_QUALIFIED, "")
    assert evaluate_recipe(recipe, 18.0, "淡黄色", "正常") == (JUDGEMENT_QUALIFIED, "")
    assert evaluate_recipe(recipe, 22.0, "red", "正常") == (JUDGEMENT_QUALIFIED, "")
    assert evaluate_recipe(recipe, 17.9, "无色", "正常")[0] == JUDGEMENT_UNQUALIFIED
    assert "高度超出公差" in evaluate_recipe(recipe, 22.1, "无色", "正常")[1]
    verdict, reason = evaluate_recipe(recipe, 20, "红色", "正常")
    assert verdict == JUDGEMENT_UNQUALIFIED and reason == "颜色不合格"
    verdict, reason = evaluate_recipe(recipe, 20, "绿色", "正常")
    assert verdict == JUDGEMENT_UNQUALIFIED and reason == "颜色不在合格清单中"
    verdict, reason = evaluate_recipe(recipe, 20, "无色", "异常")
    assert verdict == JUDGEMENT_UNQUALIFIED and reason == "算法状态异常"
    verdict, reason = evaluate_recipe(recipe, 30, "红色", "异常")
    assert verdict == JUDGEMENT_UNQUALIFIED
    assert reason == "算法状态异常；颜色不合格；高度超出公差（合格范围 18 ~ 22）"
    assert evaluate_recipe(None, 20, "无色", "正常") == ("", "")


def test_old_database_migrates_without_losing_data():
    old = sqlite3.connect(":memory:")
    old.row_factory = sqlite3.Row
    old.executescript(
        """
        CREATE TABLE detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            detected_at TEXT NOT NULL,
            batch_no TEXT NOT NULL,
            height REAL,
            color TEXT,
            status TEXT NOT NULL,
            error_message TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO detections(detected_at, batch_no, height, color, status, error_message)
        VALUES ('2026-12-01 08:00:00', '旧批次', 12.5, '无色', '正常', '');
        """
    )
    old.commit()
    init_db(old)
    columns = {row[1] for row in old.execute("PRAGMA table_info(detections)").fetchall()}
    assert {"recipe_name", "judgement", "judgement_reason"} <= columns
    tables = {row[0] for row in old.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "recipes" in tables
    repo = DetectionRepository(old)
    old_row = repo.latest(1)[0]
    assert old_row["batch_no"] == "旧批次"
    assert old_row["judgement"] == ""
    new_id = repo.insert(
        detected_at="2026-12-30 09:00:00",
        batch_no="新批次",
        height=20.0,
        color="无色",
        status="正常",
        recipe_name="标准配方",
        judgement="合格",
        judgement_reason="",
    )
    saved = repo.get_by_id(new_id)
    assert saved["recipe_name"] == "标准配方"
    assert saved["judgement"] == "合格"
    assert saved["judgement_reason"] == ""
    old.close()
