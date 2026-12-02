@echo off
setlocal
cd /d "%~dp0"
echo BoilerMech Logistics - starting (Supabase PostgreSQL)
echo Open http://127.0.0.1:18765 once started. Keep this window open while you use the system.
rem OCR: Tesseract when it is installed (any usual folder), otherwise Windows' own OCR is used automatically.
if not defined TESSERACT_CMD if exist "%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe" set "TESSERACT_CMD=%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe"
if not defined TESSERACT_CMD if exist "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe" set "TESSERACT_CMD=%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"
if not defined TESSERACT_CMD if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" set "TESSERACT_CMD=%ProgramFiles%\Tesseract-OCR\tesseract.exe"
where py >nul 2>nul
if %errorlevel%==0 (set "PYTHON=py") else (set "PYTHON=python")
rem One-time check that the Python packages are present; installs only what is missing.
%PYTHON% -c "import pymupdf, pytesseract, PIL, openpyxl, psycopg, requests, bs4" >nul 2>nul
if errorlevel 1 goto install
goto ocr
:install
echo Installing the Python packages the system needs - one time only, needs internet...
%PYTHON% -m pip install --disable-pip-version-check -q -r requirements.txt
:ocr
rem OCR self-test: reads a generated picture with Tesseract or Windows' own OCR.
rem Tesseract that is already on this PC is always used as it is (PATH, TESSERACT_CMD, the installer's registry
rem entry, or the usual folders) and is never downloaded again. Only when NO Tesseract is found and Windows OCR
rem does not work either, Tesseract OCR is installed once with winget (needs internet; Windows may ask).
%PYTHON% backend\ocr_engine.py --selftest
if not errorlevel 1 goto start
%PYTHON% backend\ocr_engine.py --find
if not errorlevel 1 goto ocrfound
where winget >nul 2>nul
if errorlevel 1 goto ocrhelp
echo Installing Tesseract OCR - one time only, about a minute...
winget install -e --id UB-Mannheim.TesseractOCR --silent --accept-package-agreements --accept-source-agreements >nul 2>nul
if not defined TESSERACT_CMD if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" set "TESSERACT_CMD=%ProgramFiles%\Tesseract-OCR\tesseract.exe"
if not defined TESSERACT_CMD if exist "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe" set "TESSERACT_CMD=%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"
%PYTHON% backend\ocr_engine.py --selftest
if not errorlevel 1 goto start
:ocrhelp
echo OCR is not ready on this PC: PDFs with text still work; pictures and scanned pages need OCR - see README.md "OCR".
goto start
:ocrfound
echo Tesseract is installed but could not read the test picture (reason above) - it was NOT downloaded again.
echo Fix: reinstall Tesseract OCR with the English language, or set TESSERACT_CMD to its tesseract.exe - see README.md "OCR".
:start
rem Opens the browser only when the server really answers.
start "" /min powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0WAIT_FOR_SERVER.ps1"
%PYTHON% pg_launcher.py serve
if errorlevel 1 (echo Server start failed. See README.md - "Troubleshooting". & pause & exit /b 1)
