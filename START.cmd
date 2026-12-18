@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
set "PYTHON=py -3"
where py.exe >nul 2>nul
if errorlevel 1 set "PYTHON=python"
%PYTHON% -X utf8 -B demo.py
if errorlevel 1 goto failed
echo.
%PYTHON% -X utf8 -B -m unittest discover -s tests -v
if errorlevel 1 goto failed
echo.
echo Перевірку завершено.
popd
pause
exit /b 0
:failed
echo.
echo Виникла помилка. Перевірте, чи встановлено Python 3.10 або новіший.
popd
pause
exit /b 1
