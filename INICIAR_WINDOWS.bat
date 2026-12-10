@echo off
cd /d "%~dp0"
if exist "%~dp0runtime\pythonw.exe" (
  start "" "%~dp0runtime\pythonw.exe" "%~dp0launcher.py"
  exit /b 0
)
where pyw >nul 2>&1
if not errorlevel 1 (
  py -3 -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
  if not errorlevel 1 (
    start "" pyw -3 "%~dp0launcher.py"
    exit /b 0
  )
)
where pythonw >nul 2>&1
if not errorlevel 1 (
  python -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
  if not errorlevel 1 (
    start "" pythonw "%~dp0launcher.py"
    exit /b 0
  )
)
echo CAISSA requer Python 3.10 ou superior com Tcl/Tk.
echo Instale pelo site https://www.python.org/downloads/ e marque Add Python to PATH.
pause
exit /b 1
