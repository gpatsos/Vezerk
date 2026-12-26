@echo off
rem joytest.bat - builds build\joytest.d64: JOYTEST (the joysticks read as
rem VEZERK reads them) and JOYBASIC (BASIC's JOY(1) / JOY(2))
setlocal
cd /d "%~dp0.."
if not defined CC65 set CC65=c:\cc65
if not defined VICE set VICE=D:\Emulatoren\GTK3VICE-3.6.1-win64
set CC65BIN=%CC65%\bin
if not exist "%CC65BIN%\ca65.exe" set CC65BIN=%CC65%
if not exist "%CC65BIN%\ca65.exe" set CC65BIN=c:\cc65\bin
if not exist build mkdir build
"%CC65BIN%\ca65.exe" -t plus4 -o build\joytest.o tools\joytest.s || exit /b 1
"%CC65BIN%\ld65.exe" -C tools\joytest.cfg -o build\joytest.prg build\joytest.o || exit /b 1
"%VICE%\bin\petcat.exe" -3 -w3 -o build\joybasic.prg -- tools\joybasic.bas || exit /b 1
del /q build\joytest.d64 2>nul
"%VICE%\bin\c1541.exe" -format "joytest,jt" d64 build\joytest.d64 -write build\joytest.prg "joytest" -write build\joybasic.prg "joybasic" >nul || exit /b 1
"%VICE%\bin\c1541.exe" -attach build\joytest.d64 -list
