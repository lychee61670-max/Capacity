@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ========================================================
echo   Capacity v1.0.0 - Windows Antigravity 安装工具
echo ========================================================
echo.

set "SRC="
if exist "%~dp0plugin\plugin.json" set "SRC=%~dp0plugin"
if exist "%~dp0capacity\plugin.json" set "SRC=%~dp0capacity"
set "PLUGINS_DIR=%USERPROFILE%\.gemini\config\plugins"
set "DEST=%PLUGINS_DIR%\capacity"

if "%SRC%"=="" (
  echo [错误] 未找到插件目录（plugin 或 capacity）。
  echo 请先将压缩包完整解压缩后再运行本安装脚本。
  pause
  exit /b 1
)

if not exist "%PLUGINS_DIR%" mkdir "%PLUGINS_DIR%"
if exist "%DEST%" (
  echo 正在覆盖更新: "%DEST%"
  rmdir /s /q "%DEST%"
)

echo 正在复制插件文件到: "%DEST%"
xcopy "%SRC%" "%DEST%\" /E /I /Y /Q >nul
if errorlevel 1 (
  echo [错误] 复制插件目录失败，请确认权限或关闭占用文件后重试。
  pause
  exit /b 1
)
echo [完成] Capacity 插件已安装。
echo.
echo --- 环境检查 ---

where node >nul 2>nul
if %errorlevel%==0 (
  for /f "tokens=*" %%v in ('node -v 2^>nul') do echo [OK] Node.js: %%v
) else (
  echo [提示] 未在 PATH 中找到 node（Antigravity 通常会使用内置 Node 运行面板）
)

set "PY_FOUND=0"
python -c "import sys; exit(0 if sys.version_info[0]==3 else 1)" >nul 2>nul && set "PY_FOUND=python"
if "%PY_FOUND%"=="0" py -3 -c "import sys; exit(0 if sys.version_info[0]==3 else 1)" >nul 2>nul && set "PY_FOUND=py -3"
if "%PY_FOUND%"=="0" python3 -c "import sys; exit(0 if sys.version_info[0]==3 else 1)" >nul 2>nul && set "PY_FOUND=python3"
if "%PY_FOUND%"=="0" (
  echo [警告] 未检测到 Python 3。请安装 Python 3.9+ 并勾选 "Add Python to PATH"。
) else (
  echo [OK] Python 3 启动命令: %PY_FOUND%
)

where git >nul 2>nul
if %errorlevel%==0 (
  for /f "tokens=*" %%g in ('git --version 2^>nul') do echo [OK] %%g
) else (
  echo [警告] 未检测到 Git。版本历史与回撤功能需要安装 Git for Windows。
)

echo.
echo 下一步：打开或重启 Antigravity -> 在插件页启用 Capacity -> 打开侧边栏控制面板。
echo 历史快照仓库位置: %USERPROFILE%\.gemini\md-history
echo.
pause
