# -*- coding: utf-8 -*-
"""应用级控制器：登录/注销、窗口切换、账号/设置/密码对话框与依赖装配。"""
from __future__ import annotations

import logging
import tkinter as tk
from dataclasses import asdict
from datetime import datetime
from tkinter import filedialog, messagebox
from typing import Any, Callable

from ..models.config_store import AppSettings, ConfigStore
from ..models.errors import SettingsError, ValidationError
from ..models.recipes import RecipeRepository, RecipeService, recipe_to_display
from ..models.repository import UserRepository
from ..models.services import UserService, load_role_label
from ..views.login_view import LoginView
from ..views.main_view import MainView
from ..views.password_dialog import PasswordDialog
from ..views.recipes_dialog import RecipeDialog
from ..views.settings_dialog import SettingsDialog
from ..views.users_dialog import UsersDialog
from .detection_controller import DetectionController
from .history_controller import HistoryController

log = logging.getLogger(__name__)


class AppController:
    def __init__(
        self,
        root: tk.Tk,
        *,
        conn,
        config_store: ConfigStore,
        mock_server: Any = None,
        messagebox_module: Any = None,
        filedialog_module: Any = None,
        modal_dialogs: bool = True,
        now_fn: Callable[[], datetime] | None = None,
    ):
        self.root = root
        self.conn = conn
        self.config_store = config_store
        self.mock_server = mock_server
        self.messagebox = messagebox_module or messagebox
        self.filedialog = filedialog_module or filedialog
        self.modal_dialogs = modal_dialogs
        self._now_fn = now_fn or datetime.now

        self.user_repo = UserRepository(conn)
        self.user_service = UserService(self.user_repo)
        self.recipe_service = RecipeService(RecipeRepository(conn))

        self.current_user: dict[str, Any] | None = None
        self.login_view: LoginView | None = None
        self.main_view: MainView | None = None
        self.detection_controller: DetectionController | None = None
        self.history_controller: HistoryController | None = None
        self._active_dialog: Any = None
        self._resources_disposed = False
        self._exited = False

    # ------------------------------------------------------------------ 启动 / 登录
    def start(self) -> None:
        self._show_login()

    def _show_login(self) -> None:
        self._close_dialog()
        if self.main_view is not None:
            self.main_view.destroy()
            self.main_view = None
        self.detection_controller = None
        self.history_controller = None
        self.login_view = LoginView(self.root)
        self.login_view.on_login = self._handle_login_click
        self.login_view.on_exit = self.exit_app
        self.login_view.reset_form()
        self.login_view.present()
        log.info("登录界面已显示")

    def _handle_login_click(self) -> None:
        if self.login_view is None:
            return
        username, password = self.login_view.get_credentials()
        self.login_view.clear_error()
        if not username or not password:
            self.login_view.show_error("请输入用户名和密码。")
            return
        user = self.user_service.authenticate(username, password)
        if user is None:
            log.warning("登录失败：用户名=%s", username)
            self.login_view.show_error("用户名或密码错误。")
            self.login_view.clear_password()
            return
        self._on_login_success(user)

    def _on_login_success(self, user: dict[str, Any]) -> None:
        self.current_user = user
        log.info("用户登录成功：%s（%s）", user["username"], user["role"])
        login = self.login_view
        self.login_view = None
        if login is not None:
            login.close()
        self._open_main()

    def _open_main(self) -> None:
        if self.current_user is None:
            return
        view = MainView(self.root)
        self.main_view = view
        view.set_user(
            self.current_user["username"], load_role_label(self.current_user["role"])
        )
        view.window.protocol("WM_DELETE_WINDOW", self._on_main_close)
        view.on_settings = self.open_settings
        view.on_users = self.open_users
        view.on_recipes = self.open_recipes
        view.on_change_password = self.open_change_password
        view.on_logout = self.logout

        self.detection_controller = DetectionController(
            view,
            conn=self.conn,
            config_store=self.config_store,
            mock_server=self.mock_server,
            recipe_service=self.recipe_service,
            on_data_changed=self._on_detection_data_changed,
            now_fn=self._now_fn,
            messagebox_module=self.messagebox,
        )
        self.history_controller = HistoryController(
            view,
            conn=self.conn,
            messagebox_module=self.messagebox,
            filedialog_module=self.filedialog,
            now_fn=self._now_fn,
        )
        self._refresh_recipe_choices(view)
        self._apply_settings_to_view()
        view.set_status("就绪")
        view.present()
        log.info("主界面装配完成，当前用户=%s", self.current_user["username"])

    def _apply_settings_to_view(self) -> None:
        if self.main_view is None:
            return
        settings = self.config_store.load()
        self.main_view.set_runtime_summary(self._summary(settings))

    @staticmethod
    def _summary(settings: AppSettings) -> str:
        source = "模拟工业相机" if settings.source_type == "mock_camera" else "本地文件夹"
        algorithm = (
            "内置模拟算法服务" if settings.algorithm_mode == "mock" else "远程 HTTP 服务"
        )
        return f"图像源：{source}　|　算法：{algorithm}"

    def _on_detection_data_changed(self) -> None:
        if self.history_controller is not None:
            self.history_controller.refresh()

    def logout(self) -> None:
        if self.detection_controller is not None and self.detection_controller.is_active:
            self._warn("无法退出登录", "检测进行中，请先停止检测。")
            return
        self._close_dialog()
        username = self.current_user["username"] if self.current_user else ""
        if self.main_view is not None:
            self.main_view.destroy()
        self.main_view = None
        self.detection_controller = None
        self.history_controller = None
        self.current_user = None
        log.info("用户退出登录：%s", username)
        self._show_login()

    # ------------------------------------------------------------------ 窗口关闭 / 退出
    def _on_main_close(self) -> None:
        self.exit_app()

    def exit_app(self) -> None:
        if self._exited:
            return
        if self.detection_controller is not None and self.detection_controller.is_active:
            self.detection_controller.handle_close(self.exit_app)
            return
        self._final_exit()

    def _final_exit(self) -> None:
        if self._exited:
            return
        self._exited = True
        self._close_dialog()
        if self.login_view is not None:
            self.login_view.close()
            self.login_view = None
        if self.main_view is not None:
            self.main_view.destroy()
            self.main_view = None
        self.detection_controller = None
        self.history_controller = None
        self.dispose()
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        log.info("应用退出")

    def dispose(self) -> None:
        """释放资源；可重复调用（main() 的 finally 与测试清理都会调用）。"""
        if self._resources_disposed:
            return
        self._resources_disposed = True
        self._close_dialog()
        if self.mock_server is not None:
            try:
                self.mock_server.stop()
            except Exception:
                log.exception("停止内置模拟算法服务失败")
        try:
            self.conn.close()
        except Exception:
            pass

    # ------------------------------------------------------------------ 设置
    def open_settings(self) -> None:
        if self.main_view is None:
            return
        if self.detection_controller is not None and self.detection_controller.is_active:
            return
        self._close_dialog()
        settings = self.config_store.load()
        dialog = SettingsDialog(
            self.main_view.window, asdict(settings), modal=self.modal_dialogs
        )
        dialog.on_save = lambda: self._save_settings(dialog)
        self._active_dialog = dialog
        dialog.present()

    def _save_settings(self, dialog: SettingsDialog) -> None:
        try:
            settings = AppSettings(**dialog.get_settings()).validate()
            self.config_store.save(settings)
        except (SettingsError, ValidationError, TypeError, ValueError) as exc:
            dialog.show_error(str(exc))
            return
        dialog.close()
        if self._active_dialog is dialog:
            self._active_dialog = None
        self._apply_settings_to_view()
        if self.main_view is not None:
            self.main_view.set_status("设置已保存，将从下一次“开始检测”起生效")
        log.info(
            "设置已保存：图像源=%s，算法模式=%s", settings.source_type, settings.algorithm_mode
        )

    # ------------------------------------------------------------------ 配方管理
    def _refresh_recipe_choices(
        self, view: MainView | None = None, select_name: str | None = None
    ) -> None:
        target = view if view is not None else self.main_view
        if target is None:
            return
        names = [recipe.name for recipe in self.recipe_service.list_recipes()]
        target.set_recipe_names(names, selected=select_name)

    def _recipe_display_list(self) -> list[dict[str, Any]]:
        return [recipe_to_display(recipe) for recipe in self.recipe_service.list_recipes()]

    def open_recipes(self) -> None:
        if self.main_view is None:
            return
        if self.detection_controller is not None and self.detection_controller.is_active:
            return
        self._close_dialog()
        dialog = RecipeDialog(
            self.main_view.window,
            recipes=self._recipe_display_list(),
            modal=self.modal_dialogs,
        )
        dialog.on_add = lambda: self._recipe_add(dialog)
        dialog.on_save = lambda: self._recipe_update(dialog)
        dialog.on_delete = lambda: self._recipe_delete(dialog)
        self._active_dialog = dialog
        dialog.present()

    def _recipe_add(self, dialog: RecipeDialog) -> None:
        form = dialog.get_form()
        try:
            recipe = self.recipe_service.create(
                form["name"],
                form["qualified_colors"],
                form["unqualified_colors"],
                form["target_height"],
                form["height_tolerance"],
            )
        except ValidationError as exc:
            dialog.show_error(str(exc))
            return
        dialog.set_recipes(self._recipe_display_list())
        dialog.clear_form()
        self._refresh_recipe_choices()
        self._info(
            "新增成功",
            f"配方“{recipe.name}”已创建。\n请关闭本窗口后，在主界面“配方”下拉框选择使用。",
            parent=dialog.window,
        )
        log.info("新增配方：%s", recipe.name)

    def _recipe_update(self, dialog: RecipeDialog) -> None:
        recipe_id = dialog.get_selected_id()
        if recipe_id is None:
            dialog.show_error("请先在列表中选中要修改的配方。")
            return
        old = self.recipe_service.get_by_id(recipe_id)
        old_name = old.name if old is not None else ""
        form = dialog.get_form()
        try:
            recipe = self.recipe_service.update(
                recipe_id,
                form["name"],
                form["qualified_colors"],
                form["unqualified_colors"],
                form["target_height"],
                form["height_tolerance"],
            )
        except ValidationError as exc:
            dialog.show_error(str(exc))
            return
        dialog.set_recipes(self._recipe_display_list(), select_id=recipe.id)
        dialog.show_error("")
        if (
            self.main_view is not None
            and old_name
            and self.main_view.get_selected_recipe_name() == old_name
        ):
            self._refresh_recipe_choices(self.main_view, select_name=recipe.name)
        else:
            self._refresh_recipe_choices()
        self._info("保存成功", f"配方“{recipe.name}”已更新。", parent=dialog.window)
        log.info("修改配方：%s", recipe.name)

    def _recipe_delete(self, dialog: RecipeDialog) -> None:
        recipe_id = dialog.get_selected_id()
        if recipe_id is None:
            dialog.show_error("请先在列表中选中要删除的配方。")
            return
        recipe = self.recipe_service.get_by_id(recipe_id)
        name = recipe.name if recipe is not None else ""
        if not self.messagebox.askyesno(
            "确认删除",
            f"确定删除配方“{name}”吗？此操作不可恢复。",
            parent=dialog.window,
        ):
            return
        try:
            self.recipe_service.delete(recipe_id)
        except ValidationError as exc:
            dialog.show_error(str(exc))
            return
        dialog.set_recipes(self._recipe_display_list())
        dialog.clear_form()
        self._refresh_recipe_choices()
        self._info("删除成功", f"配方“{name}”已删除。", parent=dialog.window)
        log.info("删除配方：%s", name)

    # ------------------------------------------------------------------ 账号管理
    def open_users(self) -> None:
        if self.main_view is None:
            return
        if self.detection_controller is not None and self.detection_controller.is_active:
            return
        self._close_dialog()
        dialog = UsersDialog(
            self.main_view.window,
            users=self.user_service.list_users(),
            modal=self.modal_dialogs,
        )
        dialog.on_add_user = lambda: self._users_add(dialog)
        dialog.on_reset_selected = lambda: self._users_reset(dialog)
        dialog.on_delete_selected = lambda: self._users_delete(dialog)
        self._active_dialog = dialog
        dialog.present()

    def _refresh_users_dialog(self, dialog: UsersDialog) -> None:
        dialog.set_users(self.user_service.list_users())

    def _users_add(self, dialog: UsersDialog) -> None:
        username, password, role = dialog.get_new_account()
        try:
            self.user_service.create_user(username, password, role)
        except ValidationError as exc:
            dialog.show_error(str(exc))
            return
        dialog.clear_add_form()
        self._refresh_users_dialog(dialog)
        self._info("新增成功", f"账号“{username}”已创建。", parent=dialog.window)
        log.info("新增账号：%s（%s）", username, role)

    def _users_reset(self, dialog: UsersDialog) -> None:
        user_id = dialog.get_selected_user_id()
        if user_id is None:
            dialog.show_error("请先在列表中选中一个账号。")
            return
        new_password = dialog.get_password_input()
        if not new_password:
            dialog.show_error("请先在“密码”输入框填写新密码。")
            return
        try:
            self.user_service.reset_password(user_id, new_password)
        except ValidationError as exc:
            dialog.show_error(str(exc))
            return
        dialog.clear_password_field()
        dialog.show_error("")
        self._refresh_users_dialog(dialog)
        self._info("重置成功", "所选账号的密码已重置。", parent=dialog.window)
        log.info("重置账号密码：id=%s", user_id)

    def _users_delete(self, dialog: UsersDialog) -> None:
        user_id = dialog.get_selected_user_id()
        if user_id is None:
            dialog.show_error("请先在列表中选中一个账号。")
            return
        if self.current_user is None:
            return
        if not self.messagebox.askyesno(
            "确认删除", "确定删除所选账号吗？此操作不可恢复。", parent=dialog.window
        ):
            return
        try:
            self.user_service.delete_user(user_id, self.current_user["id"])
        except ValidationError as exc:
            dialog.show_error(str(exc))
            return
        dialog.show_error("")
        self._refresh_users_dialog(dialog)
        self._info("删除成功", "所选账号已删除。", parent=dialog.window)
        log.info("删除账号：id=%s", user_id)

    # ------------------------------------------------------------------ 修改密码
    def open_change_password(self) -> None:
        if self.main_view is None:
            return
        if self.detection_controller is not None and self.detection_controller.is_active:
            return
        self._close_dialog()
        dialog = PasswordDialog(self.main_view.window, modal=self.modal_dialogs)
        dialog.on_save = lambda: self._save_password(dialog)
        self._active_dialog = dialog
        dialog.present()

    def _save_password(self, dialog: PasswordDialog) -> None:
        if self.current_user is None:
            return
        current, new, confirm = dialog.get_values()
        if new != confirm:
            dialog.show_error("两次输入的新密码不一致。")
            return
        try:
            self.user_service.change_password(self.current_user["id"], current, new)
        except ValidationError as exc:
            dialog.show_error(str(exc))
            return
        dialog.clear_fields()
        dialog.close()
        if self._active_dialog is dialog:
            self._active_dialog = None
        self._info("修改成功", "密码已修改，下次登录请使用新密码。")
        log.info("当前用户修改密码：%s", self.current_user["username"])

    # ------------------------------------------------------------------ 工具
    def _close_dialog(self) -> None:
        dialog = self._active_dialog
        self._active_dialog = None
        if dialog is not None:
            try:
                dialog.close()
            except Exception:
                pass

    def _warn(self, title: str, message: str, parent: Any = None) -> None:
        target = parent if parent is not None else (
            self.main_view.window if self.main_view is not None else None
        )
        self.messagebox.showwarning(title, message, parent=target)

    def _info(self, title: str, message: str, parent: Any = None) -> None:
        target = parent if parent is not None else (
            self.main_view.window if self.main_view is not None else None
        )
        self.messagebox.showinfo(title, message, parent=target)
