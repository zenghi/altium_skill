@echo off
setlocal
set "PYTHON=py -3"
where py >nul 2>&1
if errorlevel 1 set "PYTHON=python"
%PYTHON% -I -B -X utf8 -c "import sys; sys.exit(sys.version_info < (3,9))" >nul 2>&1
if errorlevel 1 (
  echo Install Python 3.9 or newer with the Python launcher, then try again.
  set "RESULT=1"
  goto finish
)
%PYTHON% -I -B -X utf8 "%~dp0scripts\update_skill.py" --install %*
set "RESULT=%ERRORLEVEL%"
if "%RESULT%"=="0" echo Open a new Codex session and use $altium-pcb.
:finish
if "%~1"=="" pause
exit /b %RESULT%
