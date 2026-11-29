@echo off
setlocal
set "PY=C:\Pixaroma\ComfyUI-Easy-Install\python_embeded\python.exe"
if defined DIRECTOR_PYTHON set "PY=%DIRECTOR_PYTHON%"
if not exist "%PY%" set /p "PY=Enter full path to python.exe: "
if not exist "%PY%" (
  echo STOP: Python executable not found.
  pause
  exit /b 1
)
"%PY%" -I "%~dp0deploy.py" %*
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
