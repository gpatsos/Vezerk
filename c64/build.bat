@echo off
rem VEZERK 64, the game: build\vezerk64.d64 (C64 + Magic Voice)
rem   VEZERK 64  the loading screen (logo64.s), loads VZ GAME (fast64.s)
rem   VZ GAME    the game, packed (tools\pack64.py, depack64.s)
rem Needs cc65, VICE (c1541), Python; levels, texts and tunes are in data\,
rem the loading picture and the packer in ..\tools\common.  Set CC65 and VICE to their folders if
rem they are not in the places below.  build.bat -D CHEAT: with the T key
rem build_real.bat: the version for a real Magic Voice
setlocal
cd /d "%~dp0"
if not defined CC65 set CC65=c:\cc65
set CC65BIN=%CC65%\bin
if not exist "%CC65BIN%\ca65.exe" set CC65BIN=%CC65%
if not exist "%CC65BIN%\ca65.exe" set CC65BIN=c:\cc65\bin
if not defined VICE set VICE=D:\Emulatoren\GTK3VICE-3.11-win64
if not exist build mkdir build
if not defined NAME set NAME=vezerk64
python gen_game.py || exit /b 1
"%CC65BIN%\ca65.exe" -g -I build %* -l build\%NAME%.lst -o build\%NAME%.o vezerk64.s || exit /b 1
"%CC65BIN%\ld65.exe" -C vezerk64.cfg -m build\%NAME%.map -Ln build\%NAME%.lbl -o build\%NAME%.prg build\%NAME%.o || exit /b 1
python tools\pack64.py build\%NAME%.prg build\%NAME%.lbl build\%NAME%_game.prg || exit /b 1
python "%~dp0..\tools\common\logo.py" || exit /b 1
"%CC65BIN%\ca65.exe" -I build -o build\logo64.o logo64.s || exit /b 1
"%CC65BIN%\ld65.exe" -C logo64.cfg -o build\vz_logo.prg build\logo64.o || exit /b 1
del /q build\%NAME%.d64 2>nul
"%VICE%\bin\c1541.exe" -format "vezerk 64,vz" d64 build\%NAME%.d64 -write build\vz_logo.prg "vezerk 64" -write build\%NAME%_game.prg "vz game" >nul || exit /b 1
rem the sectors of the game 18 apart: the pace of the fast loader
python tools\interleave.py build\%NAME%.d64 "VZ GAME" 18 || exit /b 1
echo Built build\%NAME%.d64
