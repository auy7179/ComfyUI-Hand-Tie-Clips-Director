@echo off
call "%~dp0RUN.cmd" deploy --branch director-stable
exit /b %ERRORLEVEL%
