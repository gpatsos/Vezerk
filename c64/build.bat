@echo off
rem VEZERK 64, the game: build\vezerk64.d64 (C64 + Magic Voice)
rem   VEZERK 64  the loading screen (logo64.s), loads VZ GAME (fast64.s)
rem   VZ GAME    the game, packed (tools\pack64.py, depack64.s)
rem Needs cc65, VICE (c1541), Python; levels, texts and tunes come from the
rem Plus/4 version 1.0
rem (..\original\build\vz_data.inc).  Set CC65 and VICE to their folders if
rem they are not in the places below.  build.bat -D CHEAT: with the T key
setlocal
cd /d "%~dp0"
if not defined CC65 set CC65=c:\cc65
set CC65BIN=%CC65%\bin
if not exist "%CC65BIN%\ca65.exe" set CC65BIN=%CC65%
if not exist "%CC65BIN%\ca65.exe" set CC65BIN=c:\cc65\bin
if not defined VICE set VICE=D:\Emulatoren\GTK3VICE-3.11-win64
if not exist build mkdir build
if not exist ..\original\build\vz_sid.inc python ..\original\gen_vezerk.py || exit /b 1
python gen_game.py || exit /b 1
"%CC65BIN%\ca65.exe" -g -I build %* -l build\vezerk64.lst -o build\vezerk64.o vezerk64.s || exit /b 1
"%CC65BIN%\ld65.exe" -C vezerk64.cfg -m build\vezerk64.map -Ln build\vezerk64.lbl -o build\vezerk64.prg build\vezerk64.o || exit /b 1
python tools\pack64.py build\vezerk64.prg build\vezerk64.lbl build\vz_game.prg || exit /b 1
python "%~dp0..\tools\common\logo.py" || exit /b 1
"%CC65BIN%\ca65.exe" -I build -o build\logo64.o logo64.s || exit /b 1
"%CC65BIN%\ld65.exe" -C logo64.cfg -o build\vz_logo.prg build\logo64.o || exit /b 1
del /q build\vezerk64.d64 2>nul
"%VICE%\bin\c1541.exe" -format "vezerk 64,vz" d64 build\vezerk64.d64 -write build\vz_logo.prg "vezerk 64" -write build\vz_game.prg "vz game" >nul || exit /b 1
rem the sectors of the game 18 apart: the pace of the fast loader
python tools\interleave.py build\vezerk64.d64 "VZ GAME" 18 || exit /b 1
echo Built build\vezerk64.d64
