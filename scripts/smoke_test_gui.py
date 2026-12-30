# -*- coding: utf-8 -*-
"""真实控件级 GUI 冒烟（不进 mainloop）：登录、设置、检测、失败、历史、导出、账号。

运行：.venv\\Scripts\\python.exe scripts\\smoke_test_gui.py
"""
from __future__ import annotations

import logging
import os
import shutil
import sys
import time
import traceback
import uuid
from datetime import date
from pathlib import Path

import tkinter as tk
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

FAILED: list[str] = []
CALLBACK_ERRORS: list[str] = []


def check(name: str, condition: bool) -> None:
    if condition:
        print(f"[OK] {name}")
    else:
        FAILED.append(name)
        print(f"[FAIL] {name}")


class FakeMessageBox:
    def __init__(self):
        self.calls: list[tuple[str, str, str]] = []

    def showwarning(self, title, message, **kwargs):
        self.calls.append(("warning", str(title), str(message)))

    def showerror(self, title, message, **kwargs):
        self.calls.append(("error", str(title), str(message)))

    def showinfo(self, title, message, **kwargs):
        self.calls.append(("info", str(title), str(message)))

    def askyesno(self, title, message, **kwargs):
        self.calls.append(("askyesno", str(title), str(message)))
        return True


class FakeFileDialog:
    def __init__(self):
        self.save_path = ""

    def asksaveasfilename(self, **kwargs):
        return self.save_path

    def askdirectory(self, **kwargs):
        return ""


def pump(root: tk.Tk, seconds: float = 0.05) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        if CALLBACK_ERRORS:
            raise AssertionError("Tk 回调出现异常：" + CALLBACK_ERRORS[-1])
        time.sleep(0.01)


def wait_for(root: tk.Tk, predicate, timeout: float, message: str) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        root.update()
        if CALLBACK_ERRORS:
            raise AssertionError("Tk 回调出现异常：" + CALLBACK_ERRORS[-1])
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError(f"等待超时：{message}")


def main() -> int:
    home = PROJECT_ROOT / ".tmp" / f"smoke-home-{uuid.uuid4().hex[:8]}"
    home.mkdir(parents=True, exist_ok=True)
    os.environ["LIQUID_DETECTOR_HOME"] = str(home)

    from liquid_detector.app import build_app
    from liquid_detector.common.logging_setup import setup_logging
    from liquid_detector.models.config_store import AppSettings

    logfile = setup_logging(level=logging.ERROR)
    root = tk.Tk()
    root.withdraw()

    def report_callback_exception(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        CALLBACK_ERRORS.append(text)
        print(text, file=sys.stderr)

    root.report_callback_exception = report_callback_exception
    mb = FakeMessageBox()
    fd = FakeFileDialog()
    app = None
    try:
        app = build_app(
            root,
            messagebox_module=mb,
            filedialog_module=fd,
            modal_dialogs=False,
        )
        pump(root, 0.2)

        # ---------- 登录 ----------
        check("登录窗口已显示", app.login_view is not None and bool(app.login_view.window.winfo_exists()))
        check("启动即创建日志文件", logfile.exists())
        app.login_view.username_var.set("admin")
        app.login_view.password_var.set("wrong")
        app.login_view.on_login_click()
        pump(root, 0.05)
        check("错误密码无法进入主界面", app.main_view is None)
        check("错误密码有界面提示", "密码错误" in app.login_view.error_label.cget("text"))
        app.login_view.username_var.set("admin")
        app.login_view.password_var.set("123")
        app.login_view.on_login_click()
        pump(root, 0.3)
        check("admin / 123 登录成功并进入主界面", app.main_view is not None and app.login_view is None)
        view = app.main_view
        check("Notebook 含检测与历史两页", len(view.notebook.tabs()) == 2)
        check("顶部显示当前用户", "admin" in view.user_label.cget("text"))
        check("默认图像源/算法为模拟模式", "模拟工业相机" in view.runtime_label.cget("text") and "模拟算法" in view.runtime_label.cget("text"))
        check("主界面初始无历史", len(view.latest_tree.get_children()) == 0)
        check("启动按钮可用，停止按钮禁用", str(view.start_button.cget("state")) == "normal" and str(view.stop_button.cget("state")) == "disabled")

        # ---------- 批次号校验 ----------
        mb.calls.clear()
        app.detection_controller.start()
        pump(root, 0.05)
        check("空批次号被拦截并提示", not app.detection_controller.is_active and any(c[0] == "warning" and "批次号" in c[1] for c in mb.calls))

        # ---------- 配方管理 ----------
        app.open_recipes()
        pump(root, 0.1)
        recipe_dialog = app._active_dialog
        check("配方管理对话框成功加载", recipe_dialog is not None and len(recipe_dialog.recipes_tree.get_children()) == 0)
        recipe_dialog.name_var.set("标准A")
        recipe_dialog.qualified_text.insert("1.0", "无色\n淡黄色")
        recipe_dialog.unqualified_text.insert("1.0", "浅绿色")
        recipe_dialog.target_var.set("20")
        recipe_dialog.tolerance_var.set("10")
        recipe_dialog.on_add_click()
        pump(root, 0.05)
        created_recipe = app.recipe_service.get_by_name("标准A")
        check(
            "新增配方成功（合格/不合格颜色、目标高度、公差）",
            created_recipe is not None
            and created_recipe.qualified_colors == ("无色", "淡黄色")
            and created_recipe.unqualified_colors == ("浅绿色",)
            and created_recipe.target_height == 20.0
            and created_recipe.height_tolerance == 10.0,
        )
        check("配方列表刷新", len(recipe_dialog.recipes_tree.get_children()) == 1)
        check("主界面配方下拉框同步", "标准A" in tuple(view.recipe_combo.cget("values")))
        recipe_dialog.select_recipe(created_recipe.id)
        recipe_dialog.on_save_click()
        pump(root, 0.05)
        check(
            "保存修改配方成功",
            app.recipe_service.get_by_name("标准A") is not None
            and recipe_dialog.error_label.cget("text") == "",
        )
        recipe_dialog.close()
        app._active_dialog = None
        pump(root, 0.05)
        view.recipe_var.set("标准A")
        check("主界面可选择配方", view.get_selected_recipe_name() == "标准A")

        # ---------- 正常连续检测（内置模拟相机 + 内置模拟算法）----------
        mb.calls.clear()
        view.set_batch_no("冒烟批次-001")
        app.detection_controller.start()
        check("开始检测后检测器处于活跃状态", bool(app.detection_controller.is_active))
        wait_for(root, lambda: app.detection_controller.repo.count() >= 4, 25, "连续四轮检测保存")
        check("连续检测已自动保存多轮记录", app.detection_controller.repo.count() >= 4)
        app.detection_controller.request_stop()
        wait_for(root, lambda: not app.detection_controller.is_active, 8, "停止检测完成")
        pump(root, 0.1)
        rows, total, _ = app.detection_controller.repo.query_page({"batch": "冒烟批次-001"}, 1, 20)
        check("模拟检测结果已写入 SQLite", total >= 1)
        first_saved = rows[-1]
        check("成功记录字段完整", first_saved["height"] is not None and bool(first_saved["color"]) and first_saved["status"] in ("正常", "异常"))
        check("界面展示原始图像与三项结果", view.height_value_label.cget("text") not in ("", "—") and view.color_value_label.cget("text") not in ("", "—") and view.status_value_label.cget("text") in ("正常", "异常"))
        check("最近 20 条表格已刷新", len(view.latest_tree.get_children()) >= 1)
        check("历史表格已刷新", len(view.history_tree.get_children()) >= 1)
        check("停止后开始按钮恢复、停止按钮禁用", str(view.start_button.cget("state")) == "normal" and str(view.stop_button.cget("state")) == "disabled")
        check("阶段回到已停止", "已停止" in view.stage_label.cget("text"))
        check("模拟结果按约定顺序（15/无色）", first_saved["height"] == 15.0 and first_saved["color"] == "无色" and first_saved["status"] == "正常")
        by_height = {
            round(float(r["height"]), 2): r
            for r in rows
            if r["height"] is not None
        }
        r15 = by_height.get(15.0)
        r32 = by_height.get(32.5)
        r8 = by_height.get(8.2)
        r41 = by_height.get(41.7)
        check(
            "配方判定合格并记录配方名",
            r15 is not None
            and r15["judgement"] == "合格"
            and r15["recipe_name"] == "标准A"
            and r15["judgement_reason"] == "",
        )
        check(
            "高度超出公差判不合格",
            r32 is not None
            and r32["judgement"] == "不合格"
            and "高度超出公差" in r32["judgement_reason"],
        )
        check(
            "未知颜色判不合格且说明原因",
            r8 is not None
            and r8["judgement"] == "不合格"
            and "颜色不在合格清单中" in r8["judgement_reason"],
        )
        check(
            "算法状态异常也判不合格",
            r41 is not None
            and r41["judgement"] == "不合格"
            and "算法状态异常" in r41["judgement_reason"],
        )
        check(
            "界面显示判定结果",
            view.judgement_value_label.cget("text") in ("合格", "不合格"),
        )
        first_latest_iid = view.latest_tree.get_children()[0]
        first_history_iid = view.history_tree.get_children()[0]
        check(
            "最近/历史表格包含配方与判定列",
            len(view.latest_tree.item(first_latest_iid, "values")) == 8
            and len(view.history_tree.item(first_history_iid, "values")) == 8
            and view.latest_tree.item(first_latest_iid, "values")[5] == "标准A"
            and view.latest_tree.item(first_latest_iid, "values")[6] in ("合格", "不合格"),
        )
        valid_abnormal = [
            r for r in rows if r["status"] == "异常" and not r["error_message"]
        ]
        check(
            "有效异常结果被保存、界面展示且不弹窗",
            bool(valid_abnormal)
            and not mb.calls
            and app.detection_controller.is_active is False,
        )
        check("异常结果后无需确认即继续连续检测", bool(valid_abnormal) and app.detection_controller.repo.count() >= 4)

        # ---------- 历史筛选 / 重置 / 导出 ----------
        today = date.today().strftime("%Y-%m-%d")
        view.start_date_var.set(today)
        view.end_date_var.set(today)
        view.batch_filter_var.set("冒烟批次")
        view.color_filter_var.set("")
        view.status_filter_var.set("全部")
        app.history_controller.search()
        pump(root, 0.05)
        check("历史按日期 + 批次筛选", len(view.history_tree.get_children()) >= 1 and all("冒烟批次" in (view.history_tree.item(i, "values")[1] or "") for i in view.history_tree.get_children()))
        view.status_filter_var.set("异常")
        app.history_controller.search()
        pump(root, 0.05)
        check("历史按状态筛选仅返回异常", all(view.history_tree.item(i, "values")[4] == "异常" for i in view.history_tree.get_children()))
        app.history_controller.reset()
        pump(root, 0.05)
        check("历史重置清空筛选并恢复全部", len(view.history_tree.get_children()) == app.detection_controller.repo.count())

        export_path = home / "导出测试.csv"
        exported = app.history_controller.export_to(str(export_path))
        exported_rows = app.detection_controller.repo.count()
        check("CSV 导出成功且条数一致", exported == exported_rows and export_path.exists())
        check("CSV 带 UTF-8 BOM 与表头", export_path.read_bytes().startswith(b"\xef\xbb\xbf") and "检测时间" in export_path.read_text(encoding="utf-8-sig").splitlines()[0])
        csv_header = export_path.read_text(encoding="utf-8-sig").splitlines()[0]
        check(
            "CSV 包含配方、判定、判定说明列",
            all(col in csv_header for col in ("配方", "判定", "判定说明")),
        )

        # ---------- 异常路径：空文件夹取图超时 ----------
        empty_dir = home / "empty_images"
        empty_dir.mkdir()
        app.config_store.save(
            AppSettings(source_type="folder", folder_path=str(empty_dir), algorithm_mode="mock")
        )
        app._apply_settings_to_view()
        app.detection_controller.acquire_timeout = 0.12
        app.detection_controller.poll_interval = 0.005
        mb.calls.clear()
        before = app.detection_controller.repo.count()
        view.set_batch_no("失败批次")
        app.detection_controller.start()
        wait_for(root, lambda: (not app.detection_controller.is_active) and app.detection_controller.repo.count() > before, 5, "取图超时回到待机")
        pump(root, 0.05)
        failed_rows = app.detection_controller.repo.latest(1)
        check("取图失败也保存记录（状态异常）", len(failed_rows) == 1 and failed_rows[0]["batch_no"] == "失败批次" and failed_rows[0]["status"] == "异常")
        check("取图失败记录带错误信息", "未获取到图像" in failed_rows[0]["error_message"] and failed_rows[0]["height"] is None)
        check(
            "取图失败也记录当前配方且判定为未判定",
            failed_rows[0]["recipe_name"] == "标准A"
            and failed_rows[0]["judgement"] == ""
            and view.judgement_value_label.cget("text") == "未判定",
        )
        status_text = view.status_label.cget("text")
        check(
            "取图失败在界面内非阻塞提示并回到待机（不弹窗）",
            not mb.calls
            and "获取图像失败" in view.stage_label.cget("text")
            and ("获取不到图像" in status_text or "检测失败" in status_text),
        )
        check("失败后开始按钮恢复可用", str(view.start_button.cget("state")) == "normal")

        # ---------- 设置对话框 + 真实本地文件夹源 ----------
        image_dir = home / "input_images"
        image_dir.mkdir()
        Image.new("RGB", (320, 240), "#f87171").save(image_dir / "sample.jpg")
        app.open_settings()
        pump(root, 0.1)
        settings_dialog = app._active_dialog
        check("设置对话框成功加载", settings_dialog is not None and settings_dialog.window.winfo_exists())
        check("设置对话框默认选中本地文件夹（空目录来源）", settings_dialog.source_var.get() == "本地文件夹")
        settings_dialog.folder_var.set(str(image_dir))
        settings_dialog.algorithm_var.set("内置模拟服务")
        settings_dialog.on_save_click()
        pump(root, 0.05)
        check("设置保存后对话框关闭", app._active_dialog is None)
        check("设置持久化为本地文件夹/mock", app.config_store.load().source_type == "folder" and app.config_store.load().algorithm_mode == "mock")
        check("主界面运行摘要更新", "本地文件夹" in view.runtime_label.cget("text"))
        app.detection_controller.acquire_timeout = 2.0
        before = app.detection_controller.repo.count()
        view.set_batch_no("文件夹批次")
        app.detection_controller.start()
        wait_for(root, lambda: app.detection_controller.repo.count() > before, 8, "本地文件夹检测保存")
        app.detection_controller.request_stop()
        wait_for(root, lambda: not app.detection_controller.is_active, 5, "文件夹检测停止")
        check("本地文件夹图片成功检测并归档", (image_dir / "processed" / "sample.jpg").exists() and not (image_dir / "sample.jpg").exists())
        folder_rows, folder_total, _ = app.detection_controller.repo.query_page({"batch": "文件夹批次"}, 1, 20)
        check("文件夹批次已入库", folder_total >= 1 and folder_rows[-1]["height"] is not None and bool(folder_rows[-1]["color"]))

        # ---------- 配方删除（界面路径）与当前选择保护 ----------
        app.open_recipes()
        pump(root, 0.1)
        recipe_dialog2 = app._active_dialog
        recipe_dialog2.name_var.set("临时配方")
        recipe_dialog2.qualified_text.insert("1.0", "白色")
        recipe_dialog2.unqualified_text.insert("1.0", "黑色")
        recipe_dialog2.target_var.set("10")
        recipe_dialog2.tolerance_var.set("1")
        recipe_dialog2.on_add_click()
        pump(root, 0.05)
        temporary_recipe = app.recipe_service.get_by_name("临时配方")
        check("配方管理可新增第二个配方", temporary_recipe is not None)
        recipe_dialog2.select_recipe(temporary_recipe.id)
        recipe_dialog2.on_delete_click()
        pump(root, 0.05)
        check(
            "删除配方成功并刷新下拉框",
            app.recipe_service.get_by_name("临时配方") is None
            and "临时配方" not in tuple(view.recipe_combo.cget("values")),
        )
        check("删除其他配方后当前选中配方保留", view.get_selected_recipe_name() == "标准A")
        recipe_dialog2.close()
        app._active_dialog = None
        pump(root, 0.05)

        # ---------- 账号管理对话框 ----------
        app.open_users()
        pump(root, 0.1)
        users_dialog = app._active_dialog
        check("账号管理对话框成功加载", users_dialog is not None and len(users_dialog.users_tree.get_children()) == 1)
        users_dialog.username_var.set("operator1")
        users_dialog.password_var.set("pw123")
        users_dialog.role_var.set("操作员")
        users_dialog.on_add_user_click()
        pump(root, 0.05)
        check("新增操作员账号成功", len(users_dialog.users_tree.get_children()) == 2 and app.user_service.authenticate("operator1", "pw123") is not None)
        op_user = app.user_service.authenticate("operator1", "pw123")
        users_dialog.users_tree.selection_set(str(op_user["id"]))
        users_dialog.password_var.set("pw456")
        users_dialog.on_reset_selected_click()
        pump(root, 0.05)
        check("重置所选账号密码成功", app.user_service.authenticate("operator1", "pw123") is None and app.user_service.authenticate("operator1", "pw456") is not None)
        admin_user = app.user_service.authenticate("admin", "123")
        users_dialog.users_tree.selection_set(str(admin_user["id"]))
        users_dialog.on_delete_selected_click()
        pump(root, 0.05)
        check("禁止删除当前登录账号", len(users_dialog.users_tree.get_children()) == 2 and "当前登录" in users_dialog.error_label.cget("text"))
        users_dialog.close()
        app._active_dialog = None
        pump(root, 0.05)

        # ---------- 修改密码 ----------
        app.open_change_password()
        pump(root, 0.1)
        pwd_dialog = app._active_dialog
        check("修改密码对话框成功加载", pwd_dialog is not None)
        pwd_dialog.current_var.set("123")
        pwd_dialog.new_var.set("456")
        pwd_dialog.confirm_var.set("789")
        pwd_dialog.on_save_click()
        pump(root, 0.05)
        check("两次新密码不一致被拦截", "不一致" in pwd_dialog.error_label.cget("text"))
        pwd_dialog.confirm_var.set("456")
        pwd_dialog.on_save_click()
        pump(root, 0.05)
        check("修改密码成功且旧密码失效", app.user_service.authenticate("admin", "123") is None and app.user_service.authenticate("admin", "456") is not None)
        check("修改成功后对话框关闭", app._active_dialog is None)

        # ---------- 注销 / 多账号登录 ----------
        app.logout()
        pump(root, 0.2)
        check("退出登录后回到登录窗口", app.main_view is None and app.login_view is not None)
        app.login_view.username_var.set("operator1")
        app.login_view.password_var.set("pw456")
        app.login_view.on_login_click()
        pump(root, 0.3)
        check("操作员账号可登录且角色显示正确", app.main_view is not None and "operator1" in app.main_view.user_label.cget("text") and "操作员" in app.main_view.user_label.cget("text"))

        check("整个过程没有 Tk 回调异常", not CALLBACK_ERRORS)
        app.exit_app()
        app.dispose()
    except Exception as exc:  # noqa: BLE001
        FAILED.append(f"未捕获异常：{exc}")
        traceback.print_exc()
        try:
            if app is not None:
                app.dispose()
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass
    finally:
        try:
            shutil.rmtree(home, ignore_errors=True)
        except Exception:
            pass

    print(f"\n结果：{'全部通过' if not FAILED else f'{len(FAILED)} 项失败: {FAILED}'}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
