@echo off
call "%~dp0RUN_NEXT.cmd" rollback
exit /b %ERRORLEVEL%
