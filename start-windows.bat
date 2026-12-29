@echo off
rem Double-click to start the Observatory on Windows. It finds Python and runs run_observatory.py.
cd /d "%~dp0"

set "PYTHON="
for %%P in ("py -3" "python" "python3") do (
    if not defined PYTHON (
        %%~P -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "PYTHON=%%~P"
    )
)
if not defined PYTHON goto missing

%PYTHON% run_observatory.py %*
goto end

:missing
echo The observatory needs Python 3.12 or newer.
echo Install it from https://www.python.org/downloads/ and start this again.

:end
echo.
pause
