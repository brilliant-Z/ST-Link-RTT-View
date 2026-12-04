@echo off
setlocal
rem ============================================================
rem  ST-Link RTT 打印助手  ——  打包脚本
rem ------------------------------------------------------------
rem  三极客智嵌社 TriGeek  ·  brilliant
rem  基于 OpenOCD 适配，非原创开发
rem
rem  需要：
rem    ..\.venv            含 PySide6 + PyInstaller 的虚拟环境
rem    ..\openocd    xPack OpenOCD（打包进 exe）
rem ============================================================

set "HERE=%~dp0"
set "VENV=%HERE%..\.venv\Scripts"
set "OCD=%HERE%..\openocd"
rem 版本号：发新版时改这里，同时同步 src\rtt_gui.py 里的 APP_VER
set "VER=1.0.0"
set "NAME=STLinkRTT-v%VER%"

if not exist "%VENV%\pyinstaller.exe" (
    echo [错误] 找不到 pyinstaller: %VENV%\pyinstaller.exe
    echo        请先创建虚拟环境并安装 requirements.txt
    pause
    exit /b 1
)
if not exist "%OCD%\bin\openocd.exe" (
    echo [错误] 找不到 openocd: %OCD%
    echo        请下载 xPack OpenOCD 放到该位置
    pause
    exit /b 1
)

echo 开始打包 v%VER%，OpenOCD 会一起塞进 exe，产物约 40 MB...
"%VENV%\pyinstaller.exe" ^
  --noconfirm --clean --onefile --windowed ^
  --name %NAME% ^
  --paths "%HERE%src" ^
  --add-data "%OCD%;openocd" ^
  --distpath "%HERE%dist" ^
  --workpath "%HERE%build" ^
  --specpath "%HERE%build" ^
  "%HERE%src\rtt_gui.py"

echo.
if exist "%HERE%dist\%NAME%.exe" (
    echo [完成] %HERE%dist\%NAME%.exe
) else (
    echo [失败] 没有生成 exe，看上面的报错
)
pause
