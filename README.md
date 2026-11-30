# ChazzyTTS

Extract ChazzyTTS somewhere on your PC.

Log in to Azure: https://portal.azure.com/ \
Search for "speech" and choose "Speech Services" \
Create the service using a UK region and the "Free" pricing tier \
Copy your KEY 1 value into `_settings.env` -> `API_KEY` 

Install 64-bit Python 3.14 if you don't already have it. https://www.python.org/downloads/ \
Install 64-bit VLC Player. https://get.videolan.org/vlc/3.0.24/win64/vlc-3.0.24-win64.exe 

## Automatic-ish install
Run install.bat

## Manual install
Open a cmd terminal \
CD to your TTS directory:
```batch
cd C:\Users\<name>\...\ChazzyTTS
```
Create virtual environment:
```batch
python -m venv .venv
```
Activate the environment:
```batch
.venv\Scripts\activate
```
Install python libraries: 
```batch
pip install python-vlc
pip install azure-cognitiveservices-speech
pip install python-dotenv
pip install qasync
pip install PySide6
```
Get "microphone" audio channel: (you may need a virtual audio device)
```batch
python GetAudioDevices.py
```
Copy the bytes value into `_settings.env` -> `MAIN_CHANNEL` \
( eg. "{0.0.0.00000000}.{11111111-aaaa-0000-aaaa-aaaaaaaaaaaa}" )

Rename `_settings.env` to `settings.env`

## Then..

TTS.bat should open your TTS software \
Middle mouse button + drag to move the window around \
Right-click, exit, to close the app

## Optional
Download the font: \
Go to https://github.com/desero/pt-sans \
Download `PTN77f.ttf` and place it in ChazzyTTS folder.