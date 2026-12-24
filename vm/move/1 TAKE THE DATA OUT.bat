@echo off
rem Everything of BoilerMech Logistics out of the cloud, into the folder elogistic-data next to this file.
rem It only reads: nothing in the cloud is changed.
setlocal
cd /d "%~dp0"
title BoilerMech Logistics - take the data out of the cloud
set "WORK=%LOCALAPPDATA%\elogistic-move"
set "REL="
for %%f in ("%~dp0elogistic-?.*.zip") do set "REL=%%~ff"
if not defined REL ( echo The file elogistic-1.0.0.zip is missing next to this file. & pause & exit /b 1 )
if exist "%WORK%" rmdir /s /q "%WORK%"
mkdir "%WORK%"
echo Preparing ...
"%SystemRoot%\System32\tar.exe" -xf "%REL%" -C "%WORK%" backend/python backend/app/backend backend/app/data backend/move
if errorlevel 1 ( echo The release could not be opened. Copy the kit again. & pause & exit /b 1 )
"%WORK%\backend\python\python.exe" -X utf8 -u "%WORK%\backend\move\export_from_cloud.py" --out "%~dp0elogistic-data"
set CODE=%errorlevel%
rmdir /s /q "%WORK%"
echo.
if "%CODE%"=="0" ( echo DONE. Now copy this whole folder to the server. ) else ( echo NOT FINISHED - read the lines above, then start this file again. )
pause
exit /b %CODE%
