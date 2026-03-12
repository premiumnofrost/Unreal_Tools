@echo off
setlocal

cd /d C:\Users\qwert\OneDrive\Documents\Bot_Telegram

if not exist "config.ps1" (
    echo [ERROR] config.ps1 not found in Bot_Telegram folder.
    pause
    exit /b 1
)

start "Bot PowerShell" powershell -NoExit -ExecutionPolicy Bypass -File ".\config.ps1"

endlocal
