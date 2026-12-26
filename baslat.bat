@echo off
echo Paketler hazirlaniyor. Ilk acilis birkac dakika surer, pencereyi kapatmayin.      
setlocal
cd /d "%~dp0"
set "ORTAM=%USERPROFILE%\.sqli-tespit-venv"
if not exist "%ORTAM%\Scripts\python.exe" (
  py -3.13 -m venv "%ORTAM%" || goto hata
)
"%ORTAM%\Scripts\python.exe" -m pip install    -r requirements.txt || goto hata
start "" cmd /c "timeout /t 9 >nul & start http://localhost:8000"
"%ORTAM%\Scripts\python.exe" -m uvicorn backend.app:app --port 8000
goto :eof
:hata
echo Kurulum basarisiz. Python 3.13 kurulu mu ve internet var mi kontrol edin.
pause
exit /b 1
