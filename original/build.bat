@echo off
rem VEZERK (Commodore 364 / Plus/4 + Magic Voice): build\vezerk.d64
rem   VEZERK     boot (boot.bas): loads VZ LOGO
rem   VZ LOGO    loading screen (tools\common\logo.s / logo.py),
rem              loads VZ GAME (loadname.inc)
rem   VZ GAME    the game with the robot vocabulary, packed
rem              (tools\common\pack.py, depack.s)
rem The robot words: words\vocab.prg.
rem build.bat packed: the same game with compressed words (words\packed.bin,
rem   unpack.s), ~5.4 KB more memory free: build\vezerk_packed.d64
rem Needs cc65 and VICE: set CC65 and VICE to their folders if they are
rem not in the places below.
setlocal
cd /d "%~dp0"
set DISK=vezerk
set VZ_PACKED=
set OPTS=%*
if /i "%~1"=="packed" set DISK=vezerk_packed
if /i "%~1"=="packed" set VZ_PACKED=1
if /i "%~1"=="packed" set OPTS=%2 %3 %4 %5
if not defined CC65 set CC65=c:\cc65
if not defined VICE set VICE=D:\Emulatoren\GTK3VICE-3.6.1-win64
rem (CC65 may name the cc65 folder or its bin folder)
set CC65BIN=%CC65%\bin
if not exist "%CC65BIN%\ca65.exe" set CC65BIN=%CC65%
if not exist "%CC65BIN%\ca65.exe" set CC65BIN=c:\cc65\bin
set VICEBIN=%VICE%\bin
set COMMON=%~dp0tools\common
if not exist "%CC65BIN%\ca65.exe" (echo cc65 not found in %CC65%: set CC65 & exit /b 1)
if not exist "%VICEBIN%\c1541.exe" (echo VICE not found in %VICE%: set VICE & exit /b 1)
if not exist build mkdir build
python gen_vezerk.py || exit /b 1
set PRE=
set TOP=
set VOI=
if exist build\vz_voice.prg set PRE=-D PRELOAD
if exist build\vz_voice.prg set TOP=--top=C800
if exist build\vz_voice.prg set VOI=-write build\vz_voice.prg "vz voice"
"%CC65BIN%\ca65.exe" -g -t plus4 -I build --bin-include-dir build %OPTS% -l build\vezerk.lst -o build\vezerk.o vezerk.s || exit /b 1
"%CC65BIN%\ld65.exe" -C vezerk.cfg -m build\vezerk.map -Ln build\vezerk.lbl -o build\vezerk.prg build\vezerk.o || exit /b 1
python "%COMMON%\logo.py" || exit /b 1
"%CC65BIN%\ca65.exe" -t plus4 %PRE% -I . -I build -o build\logo.o "%COMMON%\logo.s" || exit /b 1
"%CC65BIN%\ld65.exe" -C "%COMMON%\logo.cfg" -o build\vz_logo.prg build\logo.o || exit /b 1
python "%COMMON%\pack.py" build\vezerk.prg build\vezerk.lbl build\vz_game.prg %TOP% || exit /b 1
"%VICEBIN%\petcat.exe" -w35 -o build\vz_boot.prg -- boot.bas || exit /b 1
del /q build\%DISK%.d64 2>nul
"%VICEBIN%\c1541.exe" -format "vezerk,vz" d64 build\%DISK%.d64 -write build\vz_boot.prg "vezerk" -write build\vz_logo.prg "vz logo" %VOI% -write build\vz_game.prg "vz game" >nul || exit /b 1
echo.
echo Built build\%DISK%.d64
"%VICEBIN%\c1541.exe" -attach build\%DISK%.d64 -list
