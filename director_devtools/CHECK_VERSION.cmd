@echo off
call "%~dp0RUN.cmd" check --branch director-preview3-adaptive-timeline
exit /b %ERRORLEVEL%
