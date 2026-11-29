@echo off
call "%~dp0RUN.cmd" deploy --branch director-dev
exit /b %ERRORLEVEL%
