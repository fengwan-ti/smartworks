@echo off
chcp 65001 >nul
title Reload Menus and Dicts (init_core)
cd /d "%~dp0.."

set "PY=%CD%\.venv\Scripts\python.exe"

echo ============================================================
echo   Reload menus / dicts / roles  (manage.py init_core)
echo ============================================================
echo.

if not exist "%PY%" (
    echo [ERROR] venv python not found:
    echo         %PY%
    echo         Run 1-install-deps.bat first.
    echo.
    pause
    exit /b 1
)

cd /d "%CD%\backend"
if errorlevel 1 (
    echo [ERROR] backend folder not found.
    pause
    exit /b 1
)

"%PY%" manage.py init_core
if errorlevel 1 (
    echo.
    echo [FAILED] init_core failed. Screenshot the lines above.
    echo.
    pause
    exit /b 1
)

echo.
echo ------------------------------------------------------------
echo   Current menu count:
echo ------------------------------------------------------------
"%PY%" -c "import os,django;os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings');django.setup();from apps.core.models import Menu;print('  menus      :',Menu.objects.count());print('  dirs       :',Menu.objects.filter(menu_type='dir').count())"

echo.
echo   Done. Next:
echo     1) close the two do-not-close windows  (or run 5-stop-system.bat)
echo     2) double click 3-start-system.bat
echo     3) in browser press Ctrl+F5 to hard refresh
echo.
pause