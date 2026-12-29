# build_exe.ps1 - 液体检测软件 一键打包脚本（PowerShell 5.1 兼容）
param(
    [string]$AppName = "液体检测软件",
    [switch]$SkipTests,
    [switch]$SkipExeSmoke
)

$ErrorActionPreference = "Continue"
$ProjectDir = Split-Path -Parent $PSScriptRoot
$py = Join-Path $ProjectDir ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py)) {
    throw "找不到项目虚拟环境：$py（请先在项目目录创建 .venv 并安装 pygubu / pillow / pytest / pyinstaller）"
}

Push-Location $ProjectDir
try {
    $env:PYTHONUTF8 = "1"
    $env:PYTHONIOENCODING = "utf-8"
    if (-not $SkipTests) {
        Write-Host "[1/5] pytest 门禁..."
        & $py -m pytest -q
        if ($LASTEXITCODE -ne 0) { throw "pytest 未通过，禁止打包" }

        Write-Host "[2/5] 无头 GUI 冒烟..."
        & $py (Join-Path $ProjectDir "scripts\smoke_test_gui.py")
        if ($LASTEXITCODE -ne 0) { throw "GUI 冒烟未通过，禁止打包" }
    }

    Write-Host "[3/5] 生成构建元数据..."
    & $py (Join-Path $ProjectDir "scripts\generate_build_info.py")
    if ($LASTEXITCODE -ne 0) { throw "生成 build_info.json 失败" }

    Write-Host "[4/5] PyInstaller 打包（单文件 + 无控制台，可能需要数分钟）..."
    $buildArgs = @(
        "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--noupx",
        "--name", $AppName,
        "--paths", "src",
        "--add-data", "src\liquid_detector\views\ui;liquid_detector\views\ui",
        "--add-data", "src\liquid_detector\build_info.json;liquid_detector",
        "--add-data", "src\liquid_detector\assets;liquid_detector\assets",
        "--icon", "src\liquid_detector\assets\app.ico",
        "--version-file", "version_info.txt",
        "--hidden-import", "pygubu",
        "--hidden-import", "PIL.ImageTk",
        "--hidden-import", "PIL._tkinter_finder",
        "--exclude-module", "cryptography",
        "--exclude-module", "bcrypt",
        "--exclude-module", "pygubu.plugins.customtkinter",
        "--exclude-module", "pygubu.plugins.ttkwidgets",
        "--exclude-module", "pygubudesigner",
        "src\launcher.py"
    )
    & $py @buildArgs 2>&1 | Tee-Object -FilePath (Join-Path $ProjectDir "build_pyinstaller.log")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败" }

    $exe = Join-Path $ProjectDir ("dist\" + $AppName + ".exe")
    if (-not (Test-Path -LiteralPath $exe)) { throw "产物不存在：$exe" }
    if (Test-Path -LiteralPath (Join-Path $ProjectDir ("dist\" + $AppName + "_internal"))) {
        throw "检测到 _internal 目录，违反单文件要求"
    }
    $sizeMB = [math]::Round((Get-Item -LiteralPath $exe).Length / 1MB, 1)
    Write-Host "  产物：$exe（$sizeMB MB）"

    if (-not $SkipExeSmoke) {
        Write-Host "[5/5] EXE 冒烟（启动 → 探测窗口 → WM_CLOSE 优雅退出）..."
        & $py (Join-Path $ProjectDir "scripts\exe_smoke.py")
        if ($LASTEXITCODE -ne 0) { throw "EXE 冒烟未通过" }
    } else {
        Write-Host "[5/5] 已按 -SkipExeSmoke 跳过单文件 EXE 冒烟（仅用于构建环境受限时；请另行验证）"
    }

    Write-Host ""
    Write-Host "构建成功：$exe（$sizeMB MB）"
}
finally {
    Pop-Location
}
