# -*- coding: utf-8 -*-
"""检测控制器：启动/停止会话、消费 worker 事件、主线程写库与刷新 UI。"""
from __future__ import annotations

import logging
import queue
import tkinter as tk
from datetime import datetime
from tkinter import messagebox
from typing import Any, Callable

from ..models import factory
from ..models.config_store import ConfigStore
from ..models.detection import (
    DEFAULT_ACQUIRE_TIMEOUT_SECONDS,
    DEFAULT_POLL_INTERVAL_SECONDS,
    DetectionEvent,
    DetectionSession,
    ErrorInfo,
)
from ..models.errors import ConfigurationError, ValidationError
from ..models.recipes import (
    Recipe,
    RecipeRepository,
    RecipeService,
    evaluate_recipe,
)
from ..models.repository import DetectionRepository
from ..models.services import (
    detection_display_row,
    format_height,
    format_text,
    now_iso,
    subtract_months,
    validate_batch_no,
)

log = logging.getLogger(__name__)

DEFAULT_ALGORITHM_TIMEOUT_SECONDS = 10.0


class DetectionController:
    def __init__(
        self,
        view,
        *,
        conn,
        config_store: ConfigStore,
        mock_server,
        recipe_service: RecipeService | None = None,
        on_data_changed: Callable[[], None] | None = None,
        now_fn: Callable[[], datetime] | None = None,
        messagebox_module: Any = None,
        poll_interval: float = DEFAULT_POLL_INTERVAL_SECONDS,
        acquire_timeout: float = DEFAULT_ACQUIRE_TIMEOUT_SECONDS,
        algorithm_timeout: float = DEFAULT_ALGORITHM_TIMEOUT_SECONDS,
    ):
        self.view = view
        self.repo = DetectionRepository(conn)
        self.recipe_service = recipe_service or RecipeService(RecipeRepository(conn))
        self.config_store = config_store
        self.mock_server = mock_server
        self.on_data_changed = on_data_changed or (lambda: None)
        self.messagebox = messagebox_module or messagebox
        self._now_fn = now_fn or datetime.now
        self.poll_interval = float(poll_interval)
        self.acquire_timeout = float(acquire_timeout)
        self.algorithm_timeout = float(algorithm_timeout)

        self._queue: queue.Queue[DetectionEvent] = queue.Queue()
        self._session: DetectionSession | None = None
        self._active = False
        self._stop_requested = False
        self._closing = False
        self._close_callback: Callable[[], None] | None = None
        self._batch_no = ""
        self._active_recipe: Recipe | None = None
        self._last_error: str | None = None
        self._last_error_title = ""
        self._had_result = False
        self._poll_id: str | None = None

        self.view.on_start = self.start
        self.view.on_stop = self.request_stop
        self._purge_expired()
        self.refresh_latest()

    # ------------------------------------------------------------------ 状态
    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def current_batch_no(self) -> str:
        return self._batch_no

    # ------------------------------------------------------------------ 对外动作
    def start(self) -> None:
        if self._active:
            return
        try:
            batch_no = validate_batch_no(self.view.get_batch_no())
        except ValidationError as exc:
            self.messagebox.showwarning("批次号无效", str(exc), parent=self.view.window)
            self.view.focus_batch()
            return

        recipe_name = (self.view.get_selected_recipe_name() or "").strip()
        recipe: Recipe | None = None
        if recipe_name and recipe_name != "不使用配方":
            recipe = self.recipe_service.get_by_name(recipe_name)
            if recipe is None:
                self.messagebox.showwarning(
                    "配方无效",
                    "所选配方不存在，请重新选择或创建配方。",
                    parent=self.view.window,
                )
                return

        settings = self.config_store.load()
        try:
            source = factory.create_image_source(settings)
            mock_base_url = self.mock_server.base_url if self.mock_server is not None else ""
            client = factory.create_algorithm_client(
                settings, mock_base_url=mock_base_url, timeout=self.algorithm_timeout
            )
        except ConfigurationError as exc:
            self.messagebox.showwarning("无法开始检测", str(exc), parent=self.view.window)
            return

        self._batch_no = batch_no
        self._active_recipe = recipe
        self._stop_requested = False
        self._closing = False
        self._close_callback = None
        self._last_error = None
        self._last_error_title = ""
        self._had_result = False
        self._queue = queue.Queue()
        self._active = True

        self.view.set_busy(True)
        self.view.set_stop_enabled(True)
        self.view.set_results("—", "—", "—", "未判定")
        self.view.set_preview(None)
        self.view.set_stage("正在获取图像…", "info")
        self.view.set_status(f"正在检测，批次号：{batch_no}")

        log.info(
            "开始检测：批次=%s，配方=%s，图像源=%s，算法模式=%s",
            batch_no,
            recipe.name if recipe is not None else "不使用配方",
            settings.source_type,
            settings.algorithm_mode,
        )
        session = DetectionSession(
            source=source,
            client=client,
            emit=self._queue.put,
            poll_interval=self.poll_interval,
            acquire_timeout=self.acquire_timeout,
        )
        self._session = session
        session.start()
        self._schedule_poll()

    def request_stop(self) -> None:
        if not self._active or self._stop_requested:
            return
        self._stop_requested = True
        self.view.set_stop_enabled(False)
        self.view.set_stage("正在停止…", "info")
        self.view.set_status("正在停止检测，将完成当前处理…")
        if self._session is not None:
            self._session.request_stop()
        log.info("用户请求停止检测（批次=%s）", self._batch_no)

    def handle_close(self, on_closed: Callable[[], None]) -> None:
        """窗口关闭：空闲时立即回调；检测中时等当前处理完成后回调。"""
        if not self._active:
            on_closed()
            return
        self._closing = True
        self._close_callback = on_closed
        self.view.set_stage("正在完成当前检测后退出…", "info")
        self.view.set_status("正在完成当前处理，完成后自动退出…")
        self.view.set_stop_enabled(False)
        if not self._stop_requested:
            self._stop_requested = True
            if self._session is not None:
                self._session.request_stop()
        log.info("关闭窗口：等待当前检测处理完成后退出")

    # ------------------------------------------------------------------ 轮询与事件
    def _schedule_poll(self) -> None:
        if self._active:
            try:
                self._poll_id = self.view.window.after(30, self._poll)
            except tk.TclError:
                self._active = False

    def _poll(self) -> None:
        self._poll_id = None
        if not self._active:
            return
        try:
            while True:
                event = self._queue.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass
        if self._active:
            self._schedule_poll()

    def _handle_event(self, event: DetectionEvent) -> None:
        if event.kind == "phase":
            if self._closing:
                return
            if event.payload == "acquiring":
                self.view.set_stage("正在获取图像…", "info")
            elif event.payload == "detecting":
                self.view.set_stage("正在检测…", "info")
        elif event.kind == "image":
            frame = event.payload
            self.view.set_preview(frame.jpeg_bytes)
        elif event.kind == "result":
            frame, result = event.payload
            self._handle_result(frame, result)
        elif event.kind == "error":
            self._handle_error(event.payload)
        elif event.kind == "ended":
            self._finish_session()

    def _handle_result(self, frame, result) -> None:
        self._had_result = True
        self.view.set_preview(frame.jpeg_bytes)
        recipe = self._active_recipe
        if recipe is not None:
            judgement, reason = evaluate_recipe(
                recipe, float(result.height), result.color, result.status
            )
            level = "success" if judgement == "合格" else "error"
            stage_text = f"检测完成 · 判定：{judgement}"
        else:
            judgement, reason = "", ""
            level = "error" if result.status == "异常" else "success"
            stage_text = f"检测完成（{format_text(result.status)}）"
        self.view.set_results(
            format_height(result.height),
            format_text(result.color),
            format_text(result.status),
            judgement or "未判定",
        )
        self.view.set_stage(stage_text, level)
        saved_ok = self._save_record(
            height=float(result.height),
            color=result.color,
            status=result.status,
            error_message="",
            recipe_name=recipe.name if recipe is not None else "",
            judgement=judgement,
            judgement_reason=reason,
        )
        self.refresh_latest()
        self.on_data_changed()
        if saved_ok:
            if recipe is not None:
                if judgement == "合格":
                    self.view.set_status(f"判定合格（配方：{recipe.name}）")
                else:
                    self.view.set_status(f"判定不合格（配方：{recipe.name}）：{reason}")
            else:
                self.view.set_status(
                    f"检测完成并已保存：批次 {self._batch_no}，状态 {result.status}"
                )
        else:
            self.view.set_status("检测完成，但保存结果失败，请查看日志。")

        # 检测循环完全非阻塞：包括状态为“异常”的有效结果在内，只在界面展示，
        # 不弹任何需要点击确认的对话框，直接继续下一轮。
        if self._closing or self._stop_requested:
            return
        if self._session is not None:
            self._session.resume()

    def _handle_error(self, info: ErrorInfo) -> None:
        self._last_error = info.message
        if info.category == "acquisition":
            self._last_error_title = "获取不到图像"
        elif info.category == "invalid_data":
            self._last_error_title = "检测数据非法"
        else:
            self._last_error_title = "检测失败"
        if info.frame is not None:
            self.view.set_preview(info.frame.jpeg_bytes)
        saved_ok = self._save_record(
            height=None,
            color=None,
            status="异常",
            error_message=info.message,
            recipe_name=(
                self._active_recipe.name if self._active_recipe is not None else ""
            ),
            judgement="",
            judgement_reason="",
        )
        self.refresh_latest()
        self.on_data_changed()
        self.view.set_results("—", "—", "—", "未判定")

        if info.category == "acquisition":
            self.view.set_stage("获取图像失败", "error")
            self.view.set_status(f"获取不到图像：{info.message}")
        else:
            self.view.set_stage("检测失败", "error")
            self.view.set_status(f"{self._last_error_title}：{info.message}")

        # 检测循环内不弹窗（否则会要求人工点击“确定”，打断连续检测）；
        # 错误原因已写入主界面阶段/状态栏、最近记录和历史数据库。
        if not saved_ok:
            log.error("失败记录保存失败：%s", info.message)
            self.view.set_status(
                f"{self._last_error_title}：{info.message}；失败记录保存失败，请查看日志。"
            )
        log.warning(
            "检测失败（批次=%s，类别=%s）：%s", self._batch_no, info.category, info.message
        )

    def _finish_session(self) -> None:
        was_closing = self._closing
        callback = self._close_callback
        self._active = False
        self._session = None
        try:
            self.view.set_busy(False)
        except tk.TclError:
            pass

        if was_closing:
            self._closing = False
            self._close_callback = None
            if callback is not None:
                callback()
            return

        if self._last_error:
            title = self._last_error_title or "检测失败"
            self.view.set_status(f"{title}：{self._last_error} 已回到待机，可重新开始")
        else:
            self.view.set_stage("已停止", "idle")
            self.view.set_status("检测已停止，可重新开始")
        self._stop_requested = False
        log.info("检测会话结束（批次=%s）", self._batch_no)

    # ------------------------------------------------------------------ 数据
    def _save_record(
        self,
        *,
        height: float | None,
        color: str | None,
        status: str,
        error_message: str,
        recipe_name: str = "",
        judgement: str = "",
        judgement_reason: str = "",
    ) -> bool:
        try:
            self.repo.insert(
                detected_at=now_iso(self._now_fn()),
                batch_no=self._batch_no,
                height=height,
                color=color,
                status=status,
                error_message=error_message,
                recipe_name=recipe_name,
                judgement=judgement,
                judgement_reason=judgement_reason,
            )
            self._purge_expired()
            return True
        except Exception as exc:  # noqa: BLE001 - 数据库异常不崩溃 GUI，也不弹窗阻塞循环
            log.exception("保存检测记录失败")
            return False

    def _purge_expired(self) -> None:
        try:
            cutoff = subtract_months(self._now_fn(), 6)
            removed = self.repo.purge_before(now_iso(cutoff))
            if removed:
                log.info("已清理超过 6 个月的检测记录 %s 条", removed)
        except Exception:
            log.exception("清理过期检测记录失败")

    def refresh_latest(self) -> None:
        rows = self.repo.latest(20)
        self.view.set_latest_rows([detection_display_row(r) for r in rows])
