# 液体检测软件 v1.0.0 · 交付清单

填写日期：2026-12-28（配方功能更新：2026-12-30）
项目目录（Git 仓库，后续统一开发位置）：`D:\vscode\project\liquid-detector`

## 交付物

| 交付物 | 路径 | 大小 | SHA-256 |
|---|---|---|---|
| **推荐运行（已验证）**：免解压版 EXE（含配方功能） | `dist\液体检测软件_免解压版\液体检测软件.exe` | 4,966,668 字节（4.7 MB，同级 `_internal` 为依赖） | `60742BBA0FA615F6E113B0E853619E69581E0F1CB9B7E05F99F6989A2E43A1C6` |
| 免解压版压缩包（便于拷贝） | `dist\液体检测软件_免解压版.zip` | 23,249,000 字节（22.2 MB） | `FE1851B1E2175CB884034B0B319A97AF68C64FC33B5CFA5ED16DA04900590B67` |
| 单文件 EXE（当前机器不可用，保留备用） | `dist\液体检测软件.exe` | 23,167,824 字节（22.1 MB） | `BD9B41AB8229F8C06365007079D55E1612C9F4EC70F77795A7D66DEAB48966B6` |
| 一键启动脚本 | `启动.bat` | 799 字节 | 优先启动 `dist\液体检测软件_免解压版\液体检测软件.exe`；其次单文件 EXE；最后 `.venv` 源码启动 |
| 源码入口 | `run.py`、`src\launcher.py` | — | 开发/打包入口 |
| 文档 | `README.md`、`docs\requirements.md`、`docs\architecture.md`、本清单 | — | 使用/需求/架构/交付证据 |
| 截图 | `docs\screenshots\*.png`、`docs\app_icon.png` | — | 实际窗口截图 |

EXE 文件属性（右键 → 详细信息）已核对：

- FileDescription：液体检测软件
- ProductName：液体检测软件
- FileVersion：1.0.0
- ProductVersion：1.0.0
- OriginalFilename：液体检测软件.exe
- LegalCopyright：Copyright 2026

## 门禁与验证结果

| 项目 | 命令 | 结果 |
|---|---|---|
| 语法编译 | `python -m compileall -q src\liquid_detector` | 通过（退出码 0） |
| Model 单元测试 | `.venv\Scripts\python.exe -m pytest -q` | **55 passed**（含新增 `test_recipes.py`：配方 CRUD/校验/判定规则/旧库迁移；约 4 秒） |
| `.ui` 语义校验 | 技能自带 `check_ui.py` 检查 6 个 `.ui`（新增 `recipes.ui`） | **6/6 通过**；主界面新增配方下拉、判定行与配方/判定列；配方管理 Treeview 5 列；无缺列/缺 anchor/错误回调 |
| 无头 GUI 冒烟 | `.venv\Scripts\python.exe scripts\smoke_test_gui.py` | **全部通过**；覆盖登录/错误密码、批次校验、连续自动检测≥4 轮、有效异常界面展示且不弹窗并自动继续、历史筛选/重置、CSV 导出、取图超时失败记录且界面内非阻塞提示（不弹窗）、设置保存、真实本地文件夹检测并归档、账号新增/重置/禁止删除当前账号、修改密码、注销与操作员登录；无 Tk 回调异常 |
| 视觉检查 | 实际窗口截图（1280×860 默认、1120×760 最小）与 4 个对话框截图 | 已人工审阅；中文无截断/重叠，最小尺寸内容完整，表格行高 27px（字体度量计算） |
| 单文件 EXE 构建 | `scripts\build_exe.ps1 -SkipExeSmoke` | 成功；PyInstaller 6.22.3，`--onefile --windowed --noupx`，图标与版本资源注入成功，无 `_internal` 目录；产物 22.1 MB |
| 单文件 EXE 启动冒烟 | 默认 `scripts\build_exe.ps1` 第 5 步 | **本会话环境受限，未能在沙箱内运行**：PyInstaller onefile 自解压被当前 Windows 受限令牌拦截（`[PYI-...:ERROR] Failed to create parent directory structure`；官方 yt-dlp EXE 同样复现，属于已知受限环境限制）。错误发生在进入应用代码之前，**不是应用启动日志/功能报错**。在正常 Windows 桌面会话中请直接双击 EXE；脚本默认会在正常环境中执行该启动/退出冒烟。 |
| 免解压版打包 EXE 启动冒烟 | `python scripts\exe_smoke.py --exe .tmp\onedir-final-dist\液体检测软件\液体检测软件.exe` | **通过**：探测到可见窗口“液体检测软件”；`WM_CLOSE` 优雅退出，退出码 0；启动/退出日志完整。使用与单文件版相同的应用代码、依赖、`.ui`/图标资源与 `--windowed` 配置（仅打包形态为 `--onedir`），证明冻结运行时本身可启动、可退出。 |
| `启动.bat` 实测 | 双击/执行根目录 `启动.bat`（`LIQUID_DETECTOR_HOME` 重定向到临时测试目录） | **通过**：成功启动 `dist\液体检测软件_免解压版\液体检测软件.exe`，进程窗口标题“液体检测软件”，启动日志完整（`应用启动完成`）。 |
| 数据目录自动回退实测 | 不设置 `LIQUID_DETECTOR_HOME`，执行 `启动.bat` / `python scripts\exe_smoke.py --exe ... --default-home` | **通过**：本机 `%LOCALAPPDATA%` 不可写时，免解压版自动把数据放进 `dist\液体检测软件_免解压版\液体检测软件数据\`，生成 `data\app.db`、`logs\app.log`，日志第一行显示实际“数据目录=...”，窗口标题“液体检测软件”，`WM_CLOSE` 退出码 0。 |
| 检测循环无弹窗实测 | 无头 GUI 冒烟（模拟算法第 4 轮返回有效 `status=异常`；空文件夹取图超时） | **通过**：有效异常结果写入 SQLite、界面展示并自动继续；全程未调用任何消息框（`mb.calls == []`）；取图失败只写失败记录并在阶段条/状态栏红色提示，然后回到待机；不再需要点击“确定”。 |
| 配方功能实测 | 无头 GUI 冒烟（新建“标准A”：合格颜色 无色/淡黄色、不合格颜色 浅绿色、目标 20、公差 ±10；选配方后检测；另新增并删除“临时配方”） | **通过**：配方新增/修改/删除/下拉框同步；15.0 无色 正常 → 合格；32.5 淡黄色 正常 → 不合格（高度超出公差）；8.2 浅蓝色 → 不合格（颜色不在合格清单中+高度超差）；41.7 淡黄色 状态异常 → 不合格（算法状态异常）；界面判定、最近/历史表格、CSV 配方/判定/判定说明列均验证；取图失败记录保留配方名且判定未判定；整个检测仍无弹窗。 |

> 说明：本会话的 DSH Windows 沙箱/受限令牌禁止 PyInstaller onefile 在运行期自解压与写 DLL（沙箱内用最小 PyInstaller onefile 也复现同样错误）；用户在实际桌面点击根目录 `启动.bat`（当时仍指向单文件版）也弹出 `Could not create temporary directory!`，确认单文件版在当前机器环境不可用。已将根目录 `启动.bat` 改为优先启动已验证的**免解压版文件夹**，并把该文件夹解压到 `dist\液体检测软件_免解压版\`；实测 `启动.bat` 可启动窗口。之后用户再次点击 `启动.bat` 时，免解压版因 `%LOCALAPPDATA%\液体检测软件` 无写权限（`PermissionError: [WinError 5] 拒绝访问`）在日志初始化阶段失败；已修复 `common/config.py`，加入可写数据目录自动回退（LocalAppData → RoamingAppData → 程序目录“液体检测软件数据” → 其他可写位置），并重新打包免解压版与单文件版；无环境变量实测 `启动.bat` 成功，数据自动落到 `dist\液体检测软件_免解压版\液体检测软件数据\`。当前环境请勿直接双击单文件 EXE。

## 兼容环境

- 目标系统：Windows 11 64 位。
- 源码/测试：Python 3.12.14（官方 CPython），Tk 8.6.12，SQLite 3.53.1。
- 运行依赖已冻结进 EXE：pygubu 0.43、Pillow 13.0.0（及其运行时 DLL）、Tk/Tcl、sqlite3、标准库。
- 不依赖客户机安装 Python；不依赖联网（除“远程 HTTP 服务”模式需要可达的算法服务地址）。

## 数据与配置迁移提示

- 所有可写数据位于 `%LOCALAPPDATA%\液体检测软件\`：`data\app.db`、`config.json`、`logs\app.log`。
- 备份/迁移时整体复制该目录；替换 EXE 不影响数据。
- 首次运行种子账号 `admin / 123`，请登录后立即在“账号管理”或“修改密码”中修改。
- 如运行 `-SkipExeSmoke` 构建，仅跳过单文件 EXE 黑盒启动检查，其他门禁仍执行；正式发布建议在普通 Windows 会话运行不带该开关的脚本。

## 遗留风险与后续事项

1. 真实相机（海康 MV-CS016-10GC/MVS SDK）未接入真机，仅模拟相机+真实文件夹；拿到硬件/SDK 后补 `HikrobotCameraSource.capture()` 并实机验证。
2. 真实算法服务尚未提供，当前使用契约化模拟 HTTP 服务；拿到接口文档后核对字段单位/颜色枚举/错误码，必要时调整 `HttpAlgorithmClient` 与校验规则。
3. 单文件 EXE 尚未在当前受限会话中实际启动；免解压版已验证。若客户机仍出现无法自解压/杀软误报，优先使用免解压版（或代码签名/改 onedir 交付）。
4. 当前版本不保存原始检测图像、不做声音报警、不提供历史图片查看；如客户需要可作后续增强。
