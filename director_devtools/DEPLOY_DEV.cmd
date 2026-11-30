@echo off
call "%~dp0RUN.cmd" deploy --branch director-preview3-adaptive-timeline
exit /b %ERRORLEVEL%
