@echo off
call "%~dp0RUN.cmd" check --branch director-dev
exit /b %ERRORLEVEL%
