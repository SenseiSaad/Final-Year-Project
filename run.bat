@echo off
rem DocuTrust AI, one command on Windows. Double-click it, or run: run.bat [stop|logs|status|update|reset]
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run.ps1" %*
if errorlevel 1 pause
