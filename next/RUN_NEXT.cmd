@echo off
setlocal
set "ROOT=%NEXT_COMFY_ROOT%"
if not defined ROOT (
  echo Enter ComfyUI folder, or press Enter for Pixaroma default:
  echo C:\Pixaroma\ComfyUI-Easy-Install\ComfyUI
  set /p "ROOT=ComfyUI folder: "
)
if not defined ROOT set "ROOT=C:\Pixaroma\ComfyUI-Easy-Install\ComfyUI"
if not exist "%ROOT%\main.py" set /p "ROOT=Enter ComfyUI folder (contains main.py and custom_nodes): "
if not exist "%ROOT%\main.py" (
  echo STOP: ComfyUI folder not found.
  pause
  exit /b 1
)
set "PY=%NEXT_PYTHON%"
if not defined PY if defined DIRECTOR_PYTHON set "PY=%DIRECTOR_PYTHON%"
if not defined PY if exist "%ROOT%\..\python_embeded\python.exe" set "PY=%ROOT%\..\python_embeded\python.exe"
if not defined PY if exist "%ROOT%\..\python_embedded\python.exe" set "PY=%ROOT%\..\python_embedded\python.exe"
if not defined PY if exist "%ROOT%\.venv\Scripts\python.exe" set "PY=%ROOT%\.venv\Scripts\python.exe"
if not defined PY if exist "%ROOT%\venv\Scripts\python.exe" set "PY=%ROOT%\venv\Scripts\python.exe"
if not exist "%PY%" set /p "PY=Enter full path to python.exe: "
if not exist "%PY%" (
  echo STOP: Python executable not found. Set NEXT_PYTHON or enter full path.
  pause
  exit /b 1
)
"%PY%" -I "%~dp0install_next.py" %1 --comfy "%ROOT%"
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
