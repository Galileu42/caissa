@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (set PY=python) else (set PY=py -3)
%PY% --version
if errorlevel 1 (echo Instale Python 3.10 ou superior de python.org e tente novamente. & pause & exit /b 1)
%PY% -c "import zstandard" >nul 2>&1
if errorlevel 1 %PY% -m pip install zstandard
%PY% -c "import zstandard" >nul 2>&1
if errorlevel 1 (echo Falha ao instalar zstandard. Verifique a internet e execute novamente. & pause & exit /b 1)
%PY% launcher.py
pause
