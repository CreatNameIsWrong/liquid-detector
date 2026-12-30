# 液体检测软件 · 架构设计

## 1. 技术栈

| 层 | 技术 | 说明 |
|---|---|---|
| 界面 | Python 3.12 + tkinter/ttk + **pygubu 0.43** | 所有窗口/对话框以 `.ui` 定义，运行期 `pygubu.Builder` 加载；`views/` 只做控件绑定与展示 |
| 图片 | Pillow 13 | JPG/PNG/BMP 解码、模拟相机绘图、界面缩略图预览 |
| 数据 | 标准库 sqlite3 | 本地单文件 SQLite；Repository 模式；Model 零 tkinter 依赖 |
| 网络 | 标准库 urllib / http.server | 算法服务 HTTP multipart 调用；内置模拟 HTTP 服务 |
| 并发 | threading + queue + Tk `after` | worker 只做取图/HTTP；所有 UI 与 SQLite 操作都在主线程 |
| 打包 | PyInstaller 6（`--onefile --windowed --noupx`） | 单文件 EXE，带图标、版本资源与构建信息 |

## 2. 分层与模块

```
View（.ui + views/）
  只建控件/绑定展示/暴露回调；不写 SQL、不 import Model 业务
        │ 用户事件
        ▼
Controller（controllers/）
  AppController：登录、窗口切换、设置/配方/账号/密码对话框、退出
  DetectionController：会话生命周期、配方判定、worker 事件消费、主线程写库与刷新
  HistoryController：筛选校验、分页查询、CSV 导出
        │ 调用
        ▼
Model（models/，禁止 import tkinter）
  db.py            连接、schema、种子管理员（admin/123 哈希）
  repository.py    UserRepository / DetectionRepository（全部 SQL）
  recipes.py       Recipe/RecipeRepository/RecipeService、校验与 evaluate_recipe 判定规则
  security.py      PBKDF2-HMAC-SHA256 加盐哈希 + 常量时间比较
  services.py      UserService、批次号/用户名/密码校验、时间/格式化
  config_store.py  AppSettings + ConfigStore（JSON 原子写入、校验）
  image_sources.py ImageSource 协议、FolderImageSource、MockCameraSource、真机占位
  algorithm.py     AlgorithmResult、数据校验、HttpAlgorithmClient（REPLACEABLE）
  mock_service.py  MockAlgorithmServer（本机 HTTP）与确定性结果循环
  detection.py     DetectionSession（后台循环、事件、暂停/恢复/停止）
  factory.py       按设置创建图像源/算法客户端
  exporter.py      CSV 导出（UTF-8 BOM）
```

每个 View 对应独立 `.ui` + Python 类：`login_view`/`login.ui`、`main_view`/`main.ui`、`settings_dialog`/`settings.ui`、`recipes_dialog`/`recipes.ui`、`users_dialog`/`users.ui`、`password_dialog`/`password.ui`。

## 3. 数据库设计（SQLite）

### users
| 列 | 类型/约束 | 说明 |
|---|---|---|
| id | INTEGER PK AUTOINCREMENT | |
| username | TEXT NOT NULL UNIQUE COLLATE NOCASE | 1–32 位中文、字母、数字、`-`、`_` |
| password_hash | TEXT NOT NULL | PBKDF2-HMAC-SHA256 十六进制（120,000 次迭代） |
| password_salt | TEXT NOT NULL | 16 字节随机盐十六进制 |
| role | TEXT NOT NULL CHECK(role IN ('admin','operator')) | 管理员/操作员，本期权限相同 |
| created_at | TEXT NOT NULL | `YYYY-MM-DD HH:MM:SS` |

首次建库（users 为空）写入 `admin / 123`；之后不覆盖既有账号。

### detections
| 列 | 类型/约束 | 说明 |
|---|---|---|
| id | INTEGER PK AUTOINCREMENT | 表格 iid 使用该主键 |
| detected_at | TEXT NOT NULL | 本地 `YYYY-MM-DD HH:MM:SS`，排序用 |
| batch_no | TEXT NOT NULL | 操作员开始前输入；同一会话共用 |
| height | REAL NULL | 算法返回的高度数值；失败为 NULL |
| color | TEXT NULL | 算法返回的颜色名；失败为 NULL |
| status | TEXT NOT NULL CHECK(status IN ('正常','异常')) | 失败记录也记“异常”，原因在 error_message |
| error_message | TEXT NOT NULL DEFAULT '' | 失败原因/错误详情 |
| recipe_name | TEXT NOT NULL DEFAULT '' | 判定时使用的配方名称快照；未选配方为空 |
| judgement | TEXT NOT NULL DEFAULT '' | `合格` / `不合格` / 空（未判定）；失败记录为空 |
| judgement_reason | TEXT NOT NULL DEFAULT '' | 不合格原因（如算法状态异常、颜色不合格、高度超出公差） |

索引：`detected_at DESC`、`batch_no`、`status`、`color`。保留 6 个日历月：启动时和每次写入后 `DELETE WHERE detected_at < cutoff`（`subtract_months` 处理月末/闰年）。

### recipes
| 列 | 类型/约束 | 说明 |
|---|---|---|
| id | INTEGER PK AUTOINCREMENT | |
| name | TEXT NOT NULL UNIQUE COLLATE NOCASE | 配方名称，1–40 字符，忽略大小写唯一 |
| qualified_colors | TEXT NOT NULL DEFAULT '[]' | JSON 字符串数组：合格颜色清单（至少 1 个） |
| unqualified_colors | TEXT NOT NULL DEFAULT '[]' | JSON 字符串数组：不合格颜色清单（可为空；不得与合格清单重叠） |
| target_height | REAL NOT NULL | 目标高度（非负） |
| height_tolerance | REAL NOT NULL | 高度公差 ±（非负且 ≤ 目标高度） |
| created_at / updated_at | TEXT NOT NULL | 本地 ISO 时间 |

数据库 schema v2：`init_db` 幂等建表；旧 v1 的 `detections` 表自动 `ALTER TABLE` 补齐 `recipe_name/judgement/judgement_reason` 三列，原记录保留；`recipes` 表由 DDL 自动创建。

## 4. 界面地图

| 界面 | `.ui` | 关键内容 |
|---|---|---|
| 登录窗口 | `login.ui` | 标题/副标题、用户名、密码、错误提示、登录/退出、初始账号提示、版本 |
| 主窗口 | `main.ui` | 深色顶栏（标题、当前用户、修改密码/账号管理/配方管理/设置/退出登录）；Notebook 两个页签；底部状态栏 |
| 检测页 | `main.ui` → `detection_tab` | 批次号输入（必填）、配方下拉框（不使用配方/已建配方，检测中禁用）、开始检测、停止检测、运行摘要；左侧原始图像预览；右侧阶段条与高度/颜色/状态/判定；下方“最近 20 条检测记录”表格（4 行可视 + 垂直滚动，最多 20 条，含配方/判定/说明列） |
| 历史记录页 | `main.ui` → `history_tab` | 开始/结束日期、批次号、颜色、状态下拉，查询/重置/导出 CSV；历史表格（时间、批次号、高度、颜色、状态、配方、判定、说明/错误）；上下页与页码/总数 |
| 设置对话框 | `settings.ui` | 图像源类型（模拟工业相机/本地文件夹）、文件夹选择、算法模式（内置模拟服务/远程 HTTP 服务）、服务地址、API Key、超时说明 |
| 配方管理对话框 | `recipes.ui` | 配方列表（名称/合格颜色/不合格颜色/目标高度/高度公差）；配方名称、合格颜色（每行一个）、不合格颜色（每行一个）、目标高度、公差 ± 表单；新增/保存修改/删除/清空/关闭 |
| 账号管理对话框 | `users.ui` | 账号列表（用户名/角色/创建时间）、新增账号（用户名/密码/角色）、重置所选账号密码、删除所选账号、关闭 |
| 修改密码对话框 | `password.ui` | 当前密码、新密码、确认新密码、保存/取消 |

视觉规范：`common/ui.py` 的 `THEME` + 命名 ttk 样式（clam 主题）；Treeview 行高由 `font.metrics("linespace")` 计算（非默认 20px）；表单有统一间距；所有标签按背景选择命名样式。

## 5. 检测线程模型

```
Tk 主线程                      worker 线程（DetectionSession）
  DetectionController.start
    -> 创建 source/client
    -> session.start()  ──────► _run:
                                  emit phase(acquiring)
                                  _acquire(): 每 10ms 调 source.capture()
                                      │ 取到 frame
                                      ▼
                                  emit image(frame)          （主线程预览）
                                  emit phase(detecting)
                                  client.detect(jpeg)        （HTTP multipart，超时 10s）
                                      │
                                      ├─ 有效结果 → emit result(frame,result) → 暂停等待 resume()
                                      ├─ 无效数据 → emit error(invalid_data,frame) → 结束
                                      ├─ 算法异常 → emit error(algorithm,frame) → 结束
                                      └─ 取图超时 → emit error(acquisition,None) → 结束
    queue.put  ◄──────────────  emit(DetectionEvent) = queue.put
    view.window.after(30, _poll) 主线程消费事件：
      - 更新预览/阶段/结果/按钮状态
      - 写 SQLite（含失败记录）、清理过期、刷新最近/历史
- 开始检测时读取主界面所选配方（名称查找 Recipe 快照）；未选配方则不判定。有效结果由 `evaluate_recipe()` 计算判定与原因：算法状态正常 + 颜色在合格清单（且不在不合格清单）+ 高度在目标±公差内 => 合格，否则不合格；结果立即在界面显示“判定”，并把配方名/判定/原因写入 detections；随后立即 session.resume() 自动进入下一轮，检测循环内不弹任何对话框；状态异常或不合格在结果标签/表格行标红
      - 停止/失败/结束：view.set_busy(False)，开始按钮恢复
```

- 停止：`request_stop()` 置 `stop_event + resume_event`；取图阶段立即退出；已发出的算法请求等返回/超时后退出，不再开始新一轮。
- 关闭：`AppController.exit_app` → `DetectionController.handle_close(callback)`；空闲直接退出；检测中阻止强制关闭，置 closing 并请求停止，等 worker `ended` 回到主线程再销毁窗口；检测循环内没有模态对话框，因此关闭不会被弹窗阻塞。
- 所有 SQLite 读写与 widget 操作都在主线程；worker 只做图像/HTTP/纯数据操作，不触碰 tk 变量或连接。
- 取图超时、算法失败时 worker 自然结束（`ended`），Controller 将界面恢复到待机。

## 6. 算法服务契约

- 端点：`POST {base_url}/api/v1/detect`（模拟服务 `GET /health` 返回 `{"status":"ok"}`）。
- 请求：`multipart/form-data`，字段 `image` 为 JPG 文件；可选请求头 `X-API-Key`。
- 成功响应（HTTP 200）：
  ```json
  {"code": 0, "message": "ok", "data": {"height": 15.0, "color": "无色", "status": "正常"}}
  ```
- 校验规则：`code` 必须存在且为 0；`data.height` 为非负数字（非 bool、有限）；`data.color` 非空字符串；`data.status` ∈ {`正常`,`异常`}。
- 错误分类：连接失败/超时/HTTP 非 200/非 JSON/非 0 业务码 → 算法异常；缺字段/非法值 → 数据非法。两类都会写失败记录、在界面红色阶段/状态栏提示（不弹窗）、回待机。
- 模拟服务：`MockResultCycle` 固定循环 `(15.0,无色,正常) → (32.5,淡黄色,正常) → (8.2,浅蓝色,正常) → (41.7,淡黄色,异常) → (23.4,无色,正常) → (56.1,浅绿色,正常)`；可独立脚本启动用于“远程 HTTP 服务”联调。

## 7. 配置与路径

- 应用数据根：优先 `%LOCALAPPDATA%\液体检测软件`；若该位置不可写（受限账号/沙箱常见 `PermissionError: [WinError 5]`），`common/config.py` 按 `get_app_home()` 顺序探测可写目录：`%LOCALAPPDATA%` → `%APPDATA%` → 冻结态 EXE 同级 `液体检测软件数据`（源码态为项目根 `液体检测软件数据`）→ 文档目录 → 用户目录 → 系统临时目录。测试/部署可用环境变量 `LIQUID_DETECTOR_HOME` 强制指定。
- `data\app.db`：SQLite；`config.json`：图像源/算法设置；`logs\app.log`：TimedRotatingFileHandler（午夜切分，backupCount=30，UTF-8）。
- 只读资源（`.ui`、图标、`build_info.json`）：源码态在 `src/liquid_detector/...`；冻结态在 `sys._MEIPASS` 下，用 `common/config.py` 的 `resource_path/ui_path` 解析，写入数据绝不使用只读目录。
- 设置 JSON：
  ```json
  {"source_type": "mock_camera|folder", "folder_path": "...", "algorithm_mode": "mock|remote", "service_url": "http://...", "api_key": "..."}
  ```
  默认 `mock_camera` + `mock`，开箱即用。

## 8. 打包

`scripts/build_exe.ps1`：pytest → 无头 GUI 冒烟 → 生成 `build_info.json` → PyInstaller（单文件、windowed、noupx、图标、version_info.txt、`--add-data` 包含 `.ui`/图标/build_info）→ 产物检查（无 `_internal`）→ `scripts/exe_smoke.py`（启动、探测可见顶层窗口、WM_CLOSE、退出码与日志校验）。

保留 Pillow（图片预览/解码运行必需）；显式排除 `pygubudesigner`、`pygubu.plugins.customtkinter`、`pygubu.plugins.ttkwidgets`、`cryptography`、`bcrypt`。版本号在 `pyproject.toml`、`__init__.__version__`、`version_info.txt`、`build_info.json` 中统一为 1.0.0。
