@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Test uchun Telegram bot

rem ZIP fayl WinRAR ichidan ishga tushirilmasligi kerak.
echo %CD% | findstr /I /C:"\AppData\Local\Temp\Rar$" >nul
if not errorlevel 1 (
    echo.
    echo [XATO] Bot WinRAR vaqtinchalik papkasidan ishga tushirilmoqda.
    echo ZIP faylni avval Desktop yoki boshqa oddiy papkaga to'liq chiqaring.
    echo Masalan: C:\Users\user\Desktop\computer_test_bot
    echo Keyin o'sha papkadagi start.bat faylini ishga tushiring.
    echo.
    pause
    exit /b 1
)

rem Python buyrug'ini aniqlash.
where py >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py -3"
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo.
        echo [XATO] Python topilmadi. Python o'rnatilganini tekshiring.
        echo.
        pause
        exit /b 1
    )
    set "PYTHON_CMD=python"
)

rem Avvalgi buzilgan virtual muhitni avtomatik tozalash.
if exist ".venv" if not exist ".venv\Scripts\python.exe" (
    echo Buzilgan .venv topildi. Tozalanmoqda...
    rmdir /s /q ".venv"
)

rem Virtual muhit mavjud bo'lmasa yaratish.
if not exist ".venv\Scripts\python.exe" (
    echo Virtual muhit yaratilmoqda. Iltimos, oynani yopmang va Ctrl+C bosmang...
    %PYTHON_CMD% -m venv ".venv"
    if errorlevel 1 (
        echo.
        echo [XATO] Virtual muhit yaratilmadi.
        echo Papkani WinRAR ichidan emas, to'liq chiqarilgan joydan ishga tushiring.
        echo Zarur bo'lsa .venv papkasini o'chirib, start.bat ni qayta bosing.
        echo.
        pause
        exit /b 1
    )
)

set "VENV_PY=.venv\Scripts\python.exe"

rem Aynan virtual muhit ichiga paketlarni o'rnatish.
echo Kerakli kutubxonalar tekshirilmoqda...
"%VENV_PY%" -m ensurepip --upgrade >nul 2>&1
"%VENV_PY%" -m pip install --upgrade pip
if errorlevel 1 goto :install_error
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto :install_error

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo.
    echo [DIQQAT] .env fayli yaratildi.
    echo Uni ochib BOT_TOKEN, ADMIN_LOGIN, ADMIN_PASSWORD va DATABASE_URL ni kiriting.
    echo So'ng start.bat ni qayta ishga tushiring.
    notepad ".env"
    pause
    exit /b 0
)

echo.
echo Bot ishga tushirilmoqda...
"%VENV_PY%" main.py
set "BOT_EXIT=%ERRORLEVEL%"
if not "%BOT_EXIT%"=="0" (
    echo.
    echo [XATO] Bot to'xtadi. Yuqoridagi xabarni tekshiring.
)
pause
exit /b %BOT_EXIT%

:install_error
echo.
echo [XATO] Kutubxonalarni o'rnatishda xatolik yuz berdi.
echo Internetni tekshiring, .venv papkasini o'chiring va start.bat ni qayta bosing.
echo.
pause
exit /b 1
