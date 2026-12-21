@echo off
chcp 65001 >nul
setlocal
title SmartWorks - 跑全部测试
cd /d "%~dp0.."

echo ============================================================
echo   SmartWorks 全部测试
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [错误] 找不到 .venv，请先双击 1-安装依赖.bat
    pause
    exit /b 1
)

set PY=.venv\Scripts\python.exe

echo 为什么要用 pytest 而不是 manage.py test：
echo    D 和 C 的部分测试是 pytest 写法（模块级 def test_ + @pytest.fixture），
echo    而 manage.py test 是 unittest 口径，只会发现 165 个，
echo    剩下 116 个 pytest 风格的从来没被执行过。
echo    实测：manage.py test = 165 个；pytest = 281 个。
echo.

cd backend

echo --- 1/3 业务接口与数据规范 ---
%PY% manage.py check
echo.
%PY% manage.py check_schema
echo.

echo --- 2/3 前端语法（需要 node）---
cd ..
%PY% scripts\check_js_syntax.py
echo.

echo --- 3/3 全部测试（pytest，含两种写法）---
cd backend
%PY% -m pytest -o addopts="" --tb=short
set RC=%ERRORLEVEL%

echo.
echo ============================================================
if "%RC%"=="0" (
    echo   [完成] 全部通过
) else (
    echo   [注意] 有失败项，向上翻看 FAILED 行
    echo          若是 Excel 导入导出用例且报 PermissionError，
    echo          多半是临时目录权限问题，换到普通用户目录下重跑即可
)
echo ============================================================
pause
