@echo off
set MSYSTEM=
set MSYSTEM_PREFIX=
set IDF_PATH=d:\eeeessspppp\v5.4.4\esp-idf
set IDF_TOOLS_PATH=d:\222222
set PATH=d:\222222\tools\idf-python\3.11.2;d:\222222\tools\idf-python\3.11.2\Scripts;%PATH%
set PYTHON=d:\222222\tools\idf-python\3.11.2\python.exe

echo === ESP32-P4 Build ===
echo.
echo [1/3] Setting up ESP-IDF...
call %IDF_PATH%\export.bat
if %errorlevel% neq 0 exit /b 1

rem Add Git bash (MSYS2) to PATH for micro-ROS build (needs bash + make)
set PATH=E:\Git\usr\bin;%PATH%

rem Force Ninja generator for colcon/cmake (avoid Visual Studio detection)
set CMAKE_GENERATOR=Ninja

cd /d d:\servo_1\dsservo2

echo.
echo [2/3] idf.py set-target esp32p4...
idf.py set-target esp32p4

echo.
echo [3/3] idf.py build (first time: 20-40 min)...
idf.py build
if %errorlevel% neq 0 exit /b 1

echo.
echo === BUILD SUCCESS ===
echo Firmware: build\dsservo2.bin
exit /b 0
