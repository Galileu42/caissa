@echo off
cd /d "%~dp0"
where git >nul 2>&1 || (echo Instale Git para Windows. & pause & exit /b 1)
where py >nul 2>&1 && (py -3 scripts\publish.py & goto done)
python scripts\publish.py
:done
pause
