# 液体检测软件（Liquid Detector）

面向客户的 Windows 单机中文桌面应用：从**工业相机（本版为模拟源）或本地文件夹**获取图像，经 **HTTP REST 算法服务**返回“高度、颜色、状态”，在主界面实时展示、保存到本地 SQLite，并提供最近记录、历史筛选与 CSV 导出。最终交付为单文件无控制台 EXE。

![主界面检测页](docs/screenshots/main_result.png)

## 快速使用

1. 双击项目根目录的 **`启动.bat`**：它优先启动已验证可运行的 `dist\液体检测软件_免解压版\液体检测软件.exe`；也可以直接双击这个免解压版 EXE。
   - 请保持 `dist\液体检测软件_免解压版\` 文件夹完整（其中的 `_internal` 不能删除，EXE 不能单独移走）。
   - `dist\液体检测软件.exe` 是单文件版，但在当前机器环境中实测启动失败（提示 `Could not create temporary directory!`），原因是运行期自解压临时目录受限；请勿在当前环境直接使用它。备用压缩包 `dist\液体检测软件_免解压版.zip` 可用于拷贝/备份，解压后即可运行。
2. 使用初始管理员登录：**`admin / 123`**。
3. 默认配置为“模拟工业相机 + 内置模拟算法服务”，输入批次号后点击 **开始检测** 即可看到完整流程。
4. 点击顶栏 **配方管理** 创建配方（合格颜色、不合格颜色、目标高度、高度公差 ±）；关闭配方窗口后，在主界面“配方”下拉框选择要使用的配方。不选配方时仍可检测，只是“判定”显示“未判定”。
5. 点击顶栏 **设置** 可切换到**本地文件夹**（选择目录）或**远程 HTTP 服务**（填写地址 / 可选 API Key）。
6. 点击 **账号管理** 新增/删除/重置账号；点击 **修改密码** 修改当前账号密码；点击 **退出登录** 回到登录窗口。

> 首次使用后请在“账号管理”中修改默认密码。查看历史与导出只需登录，不另设密码。

## 功能清单

- **登录与账号**：多账号；管理员/操作员两种角色，当前权限相同；PBKDF2-HMAC-SHA256 加盐哈希；不能删除当前登录账号或最后一个管理员。
- **设置**：图像源（模拟工业相机 / 本地文件夹）、文件夹路径、算法模式（内置模拟 / 远程 HTTP）、服务地址、API Key；保存后下一次“开始检测”生效。
- **检测流程**：批次号手工输入（必填，1–32 位中文/字母/数字/`-`/`_`）；连续循环；取图每 10ms 重试、单轮取图 10s 超时；算法请求 10s 超时；开始后“开始检测”禁用、“停止检测”可用；停止后不再进入下一轮。
- **配方管理与判定**：顶栏“配方管理”可新增、修改、删除任意多个配方；每个配方保存合格颜色清单、不合格颜色清单、目标高度、高度公差（±，合格范围 = 目标高度 ± 公差）。主界面“配方”下拉框在开始检测前选择配方（或“不使用配方”）；检测中不可切换。
  - 判定规则：**算法状态为“正常” + 颜色在合格清单中（不在不合格清单中） + 高度在目标±公差内 = 合格**；任意一项不满足 = “不合格”。颜色同时配置在合格和不合格清单中会被拒绝保存；未列出的颜色按不合格处理；算法状态为“异常”也判不合格。
  - 未选择配方时仍正常展示算法的三项结果，但“判定”为“未判定”。
  - 检测结果实时展示“高度、颜色、状态、判定”四项；每轮记录保存当时的配方名、判定与判定说明（不弹窗，自动继续）。
- **主界面**：原始图像预览、高度、颜色、状态、判定、当前阶段；最近 20 条记录（倒序，可滚动，含配方与判定列）。
- **检测循环无弹窗（非阻塞）**：有效结果 `status = "异常"` 仅在主界面标红展示并保存，**不需要点击确认**，自动直接进入下一轮；缺失字段/非法值、服务连不上、超时、HTTP/JSON/业务码错误 → 主界面红色阶段条/状态栏提示、写入失败记录（状态异常 + 错误信息）、回到待机，不弹出模态对话框打断循环。
- **本地保存**：检测时间、批次号、高度、颜色、状态、配方名、判定、判定说明、错误信息；失败也保存（配方名保留、判定为未判定）；记录保留 6 个月，启动时及每次写入后自动清理过期数据。原始图片不落盘（当前帧仅内存预览）。旧版数据库会自动迁移补齐新增字段，原有记录不丢。
- **历史记录**：日期范围（`YYYY-MM-DD`）、批次号（模糊）、颜色（模糊）、状态筛选；每页 50 条；上一页/下一页；表格显示配方与判定、说明/错误列；CSV 导出当前筛选结果（UTF-8 BOM，Excel 可直接打开；列：检测时间、批次号、高度、颜色、状态、配方、判定、判定说明、错误信息）。
- **日志**：`logs\app.log`，按日轮转、保留 30 个备份；同时捕获 Tk 回调异常并弹窗提示。
- **EXE**：单文件、无控制台、无 UPX；应用图标与版本资源；高 DPI；启动/关闭冒烟自动验证。

详细需求与验收矩阵见 [docs/requirements.md](docs/requirements.md)；模块/数据库/线程设计见 [docs/architecture.md](docs/architecture.md)。

## 界面预览

| 登录 | 历史记录 |
|---|---|
| ![登录窗口](docs/screenshots/login.png) | ![历史记录页](docs/screenshots/main_history.png) |

| 设置 | 账号管理 | 修改密码 |
|---|---|---|
| ![设置](docs/screenshots/settings.png) | ![账号管理](docs/screenshots/users.png) | ![修改密码](docs/screenshots/password.png) |

| 配方管理 | 历史记录（含配方与判定） |
|---|---|
| ![配方管理](docs/screenshots/recipes.png) | ![历史记录](docs/screenshots/main_history.png) |

## 算法服务接口约定

端点：`POST {base_url}/api/v1/detect`

- 请求：`multipart/form-data`，字段名 `image`，内容为一帧 JPG；可选请求头 `X-API-Key`。
- 成功响应（HTTP 200）：

```json
{
  "code": 0,
  "message": "ok",
  "data": {"height": 15.0, "color": "无色", "status": "正常"}
}
```

- 校验：`code == 0`；`height` 非负数字；`color` 非空字符串；`status` 只能是 `正常` 或 `异常`。
- 本机内置模拟服务随软件启动（`127.0.0.1` 随机空闲端口，实际 URL 写入日志）。也可单独启动模拟服务供“远程 HTTP 服务”模式联调：

```powershell
.venv\Scripts\python.exe scripts\mock_algorithm_server.py --port 8000
```

然后把设置改为“远程 HTTP 服务”，地址填 `http://127.0.0.1:8000`。真实算法服务接口不同时，只需修改 `models/algorithm.py` 的适配与 `HttpAlgorithmClient`，业务层/数据层不用动。

## 图像源

- **模拟工业相机**（默认）：启动 `models/image_sources.py` 中的 `MockCameraSource`，每次生成 1440×1080 JPG 演示帧，用于无硬件联调/演示/自动化测试。
- **本地文件夹**：在设置中选择目录；每轮取修改时间最早的一张 `.jpg/.jpeg/.png/.bmp`，转码为 JPG 后送检；读取后原文件移入 `processed\`，损坏图片移入 `failed\`，不会重复处理同一文件。
- **真实海康 MV-CS016-10GC**：公开参数为 1440×1080、Sony IMX296、彩色、GigE Vision 2.0/GenICam、约 65fps。真机接入需要 MVS SDK 与相机网络配置，本期因没有硬件/SDK 只预留 `HikrobotCameraSource` 占位（调用会明确提示尚未接入），不纳入实测验收。拿到真机后按 `ImageSource` 协议实现 `capture()` 返回 `ImageFrame` 即可替换模拟源。

## 数据存放位置

默认存放在 Windows 当前用户目录下：

| 内容 | 路径 |
|---|---|
| 根目录 | `%LOCALAPPDATA%\液体检测软件\` |
| 数据库 | `%LOCALAPPDATA%\液体检测软件\data\app.db` |
| 配置 | `%LOCALAPPDATA%\液体检测软件\config.json` |
| 日志 | `%LOCALAPPDATA%\液体检测软件\logs\app.log` |
| EXE 导出文件位置 | 由用户在导出对话框中选择 |

**受限环境自动回退**：如果 `%LOCALAPPDATA%\液体检测软件` 无法创建或不可写（部分受限账号/沙箱环境会出现 `[WinError 5] 拒绝访问`），软件会自动改用第一个可写位置：

1. `%LOCALAPPDATA%\液体检测软件\`（正常环境）
2. `%APPDATA%\液体检测软件\`
3. 免解压版/EXE 所在目录下的 `液体检测软件数据\`（当前这台机器会选到这里：`dist\液体检测软件_免解压版\液体检测软件数据\`）
4. 源码运行时的项目目录 `液体检测软件数据\`
5. `文档\液体检测软件数据\`、用户目录或系统临时目录下的同类文件夹

回退目录下同样有 `data\app.db`、`config.json`、`logs\app.log`。实际选中的目录会写在日志第一行（`数据目录=...`）。测试或部署时可用环境变量 `LIQUID_DETECTOR_HOME` 强制指定整个可写目录。数据库不随 EXE 打包、也不会写到 PyInstaller 的临时解包目录；升级/替换 EXE 不会丢数据。

## 开发与测试

环境：Windows 11 x64、Python 3.12（官方 CPython，含 Tk 8.6 / sqlite3）。项目虚拟环境 `.venv` 已包含运行依赖 `pygubu 0.43`、`Pillow 13`，开发/构建依赖 `pytest 9`、`PyInstaller 6.22`。

```powershell
# 源码运行（开发入口）
.venv\Scripts\python.exe run.py

# 单元测试（55 项，纯 Model，不依赖 GUI）
.venv\Scripts\python.exe -m pytest -q

# 真实控件级无头 GUI 冒烟（不进 mainloop）
.venv\Scripts\python.exe scripts\smoke_test_gui.py

# .ui 语义校验（可选，需技能自带脚本）
.venv\Scripts\python.exe C:\Users\10514\.dsh\skills\tkinter-desktop\scripts\ai-ui-design\check_ui.py src\liquid_detector\views\ui\*.ui

# 重新生成图标（可选）
.venv\Scripts\python.exe scripts\make_icon.py
```

若需从零重建虚拟环境：使用官方 CPython 3.12 执行 `python -m venv .venv`，安装 `pygubu pillow pytest pyinstaller` 即可（当前环境的 ensurepip 曾受沙箱限制，现成 `.venv` 已可用）。

## 打包 EXE

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

脚本依次执行：pytest 门禁 → 无头 GUI 冒烟 → 生成 `src\liquid_detector\build_info.json` → PyInstaller 打包（`--onefile --windowed --noupx`，图标、版本资源、`.ui` 与资源）→ 产物检查 → EXE 冒烟（启动、探测可见窗口、`WM_CLOSE` 优雅退出、退出码/日志校验）。产物：`dist\液体检测软件.exe`。

已交付产物：

- **推荐运行（已验证）**：`dist\液体检测软件_免解压版\液体检测软件.exe`（`--onedir --windowed` 便携文件夹版，4,966,668 字节，SHA-256 `60742BBA0FA615F6E113B0E853619E69581E0F1CB9B7E05F99F6989A2E43A1C6`）。根目录 `启动.bat` 已改为优先启动它，并已实际验证：点击后出现“液体检测软件”窗口、日志正常；同一 EXE 的 `WM_CLOSE` 优雅退出冒烟通过（退出码 0）；新增“数据目录自动回退”并实测在不设置任何环境变量时，`启动.bat` 可启动、数据目录自动落到 `dist\液体检测软件_免解压版\液体检测软件数据\`。检测循环完全非阻塞：结果只在界面展示、不弹窗，异常结果自动继续下一轮；含配方管理、配方判定、旧库自动迁移。
- `dist\液体检测软件_免解压版.zip`：上述便携版的压缩包，便于拷贝（23,249,000 字节，SHA-256 `FE1851B1E2175CB884034B0B319A97AF68C64FC33B5CFA5ED16DA04900590B67`）。
- `dist\液体检测软件.exe`：单文件版（23,167,824 字节，SHA-256 `BD9B41AB8229F8C06365007079D55E1612C9F4EC70F77795A7D66DEAB48966B6`）。**在当前这台机器上无法启动**：PyInstaller onefile 运行期自解压失败（应用代码执行前即报 `Failed to create parent directory structure`；从资源管理器点击旧版 `启动.bat` 时观察到 `Could not create temporary directory!` 弹窗）。这是运行环境对自解压临时目录的限制，不是业务功能问题。它保留在 `dist` 中供正常环境备用；当前环境请使用上面的免解压版或 `启动.bat`。

**关于验证的说明（重要）**：相同应用代码/依赖/资源的 **onedir 版已实际启动并优雅退出验证通过**；单文件版因当前环境的自解压限制未能完成黑盒启动冒烟。构建脚本默认仍会在正常环境中执行单文件 EXE 冒烟；在本受限环境可用 `scripts\build_exe.ps1 -SkipExeSmoke` 仅构建。免解压版冒烟可单独执行：`python scripts\exe_smoke.py --exe "dist\液体检测软件_免解压版\液体检测软件.exe"`。完整证据见 [docs/delivery-checklist.md](docs/delivery-checklist.md)。

- 版本号统一为 `1.0.0`：`pyproject.toml`、`src/liquid_detector/__init__.py`、`version_info.txt`、`build_info.json`。
- 运行期依赖仅 `pygubu` + `Pillow`（Tkinter、sqlite3、urllib、http.server 等均为标准库）；`pygubudesigner` 不打包。
- 杀毒软件可能对无签名 onefile EXE 误报；本构建已禁用 UPX。如仍误报，可考虑代码签名或改 `--onedir` 交付（需另行验证）。

## 目录结构

```
liquid-detector/
├─ dist/液体检测软件.exe       # 最终交付（构建后生成）
├─ run.py / 启动.bat           # 源码/一键启动
├─ src/
│  ├─ launcher.py              # PyInstaller 入口
│  └─ liquid_detector/
│     ├─ app.py                # 组装入口（DPI→日志→Tk→样式→数据→UI→mainloop）
│     ├─ build_info.json       # 构建时生成
│     ├─ assets/app.ico        # 应用图标
│     ├─ common/               # 配置路径、日志、ttk 主题/DPI
│     ├─ models/               # 纯业务/数据/算法/图像源（零 tkinter）
│     ├─ views/                # 5 个 .ui 与对应 View/Dialog 类
│     └─ controllers/          # App/Detection/History 控制器
├─ scripts/                    # 测试、模拟服务、图标、打包、EXE 冒烟
├─ tests/                      # 55 项 pytest（含配方 CRUD、判定规则、旧库迁移）
├─ docs/                       # 需求/架构/交付清单/截图
├─ version_info.txt
├─ pyproject.toml
└─ CHANGELOG.md
```

## 已知边界（与客户确认）

- 真实工业相机与真实算法服务本期不具备联调条件，分别以模拟相机/模拟算法服务跑通流程并预留接口；本版**未在真机上验证**客户硬件与真实算法响应。
- 高度单位、颜色合法枚举由最终算法约定；本软件不做换算/判定，仅校验类型与合法状态并原样展示。
- 原始图像不保存到磁盘/数据库，历史仅存结构化结果与错误信息。
- 检测循环内不弹窗、无声音报警（异常/错误仅界面标红提示）；启动前校验、管理类对话框等用户主动操作仍保留消息框；不提供开机自启、安装包、云端/多人共享。
- 日志保留 30 个按日备份；检测记录按日历 6 个月自动清理。
- 单文件 EXE 在当前机器环境无法自解压（`Could not create temporary directory!`），因此当前环境请使用 `启动.bat` 或免解压版文件夹；已验证免解压版可正常启动/退出。详见交付清单。
