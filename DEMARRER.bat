@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo Python est introuvable. Installez Python depuis python.org en cochant Add python.exe to PATH.
    pause
    exit /b 1
)

py -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    echo Tkinter est introuvable. Reinstallez Python depuis python.org avec l'option Tcl/Tk.
    pause
    exit /b 1
)

py -c "import numpy, scipy, sounddevice" >nul 2>nul
if errorlevel 1 (
    echo Installation des dependances, patientez...
    py -m pip install -r requirements.txt
    if errorlevel 1 goto :error
)

py main.py
if errorlevel 1 goto :error
exit /b 0

:error
echo.
echo Une erreur est survenue. Lisez le message ci-dessus ou envoyez-le pour obtenir de l aide.
pause
exit /b 1
