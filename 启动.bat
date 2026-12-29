@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "HERE=%~dp0"
if "%HERE:~-1%"=="\" set "HERE=%HERE:~0,-1%"

rem Prefer the verified portable (onedir) build in dist\*\*.exe
for /d %%D in ("%HERE%\dist\*") do (
  if exist "%%~fD\*.exe" (
    for %%F in ("%%~fD\*.exe") do (
      start "" "%%~fF"
      exit /b 0
    )
  )
)

rem Fallback to the single-file EXE in dist
if exist "%HERE%\dist" (
  for %%F in ("%HERE%\dist\*.exe") do (
    start "" "%%~fF"
    exit /b 0
  )
)

rem Fallback to running from source with the project venv
cd /d "%HERE%\src"
if exist "%HERE%\.venv\Scripts\pythonw.exe" (
  start "" "%HERE%\.venv\Scripts\pythonw.exe" launcher.py
  exit /b 0
)
where pythonw >nul 2>nul && start "" pythonw launcher.py || start "" python launcher.py
