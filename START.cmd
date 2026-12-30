@echo off
rem Double-click me: opens Dukaan Radar in your browser. START.cmd --demo tries it with made-up shops.
setlocal
cd /d "%~dp0"
title Dukaan Radar
set "PY="
for %%P in ("py -3" "python" "python3") do if not defined PY %%~P -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 && set "PY=%%~P"
if not defined PY goto nopython
%PY% -m radar %*
if errorlevel 1 pause
exit /b

:nopython
echo.
echo   Python nahi mila. Ek baar install karna hai: free hai, python.org ka.
echo.
where winget >nul 2>&1
if errorlevel 1 goto byhand
choice /c YN /m "  Abhi install karoon"
if errorlevel 2 goto byhand
winget install -e --id Python.Python.3.13 --scope user
echo.
echo   Install poora hote hi ye window band karo aur START dobara kholo.
pause
exit /b

:byhand
echo   https://www.python.org/downloads/ kholo, download karo, aur install karte waqt
echo   "Add python.exe to PATH" par tick lagao. Phir START dobara kholo.
pause
exit /b 1
