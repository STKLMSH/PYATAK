// Команды для первого запуска бота
@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv || python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo Заполните .env и сохраните файл. Включите Message Content Intent в Discord Developer Portal.
    start "" /wait notepad.exe "%CD%\.env"
)
".venv\Scripts\python.exe" -m bot
:fail
pause
