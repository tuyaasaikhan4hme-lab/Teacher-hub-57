@echo off
chcp 65001 >nul
rem Зураг доторх бичиг уншигчийг суулгана (нэг удаа, интернет хэрэгтэй, ойролцоогоор 330 МБ).
rem Суулгасны дараа зураг интернетгүй, энэ компьютер дээр уншигдана.
set "OCR_HOME=%LOCALAPPDATA%\SmartTeacherHub\ocr"
if not "%SMART_HUB_OCR%"=="" set "OCR_HOME=%SMART_HUB_OCR%"
echo Суулгах хавтас: %OCR_HOME%
python -m venv "%OCR_HOME%" || goto :fail
"%OCR_HOME%\Scripts\python.exe" -m pip install --disable-pip-version-check -q rapidocr==3.10.0 onnxruntime==1.32.0 || goto :fail
echo [] | "%OCR_HOME%\Scripts\python.exe" -I "%~dp0ocr_worker.py" || goto :fail
echo.
echo Бэлэн боллоо. Серверээ дахин асаана уу.
if not "%1"=="/quiet" pause
exit /b 0
:fail
echo Суулгаж чадсангүй. Интернет холболтоо шалгаад дахин ажиллуулна уу.
if not "%1"=="/quiet" pause
exit /b 1
