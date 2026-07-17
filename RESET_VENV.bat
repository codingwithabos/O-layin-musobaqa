@echo off
cd /d "%~dp0"
if exist ".venv" (
    echo Eski virtual muhit o'chirilmoqda...
    rmdir /s /q ".venv"
)
echo Tayyor. Endi start.bat ishga tushiriladi.
call start.bat
