@echo off
call "%~dp0RUN_NEXT.cmd" deploy
exit /b %ERRORLEVEL%
