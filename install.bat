@echo off
cd /d "%~dp0"

python -m venv .venv || goto :fail
.venv\Scripts\python.exe -m pip install python-vlc azure-cognitiveservices-speech python-dotenv qasync PySide6 || goto :fail
.venv\Scripts\python.exe GetAudioDevices.py || goto :fail

echo.
echo Copy the bytes value of your microphone device into _settings.env
echo Rename _settings.env to settings.env
echo You can then close this installer, and TTS.bat should open your TTS software
pause
exit /b

:fail
echo.
echo Setup failed - see the error above.
pause