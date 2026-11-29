@echo off
call "%~dp0RUN.cmd" rollback
exit /b %ERRORLEVEL%
