@echo off
rem VEZERK 64 for a real Magic Voice: build\vezerk64_real.d64
rem (words\real_clean.prg, the chip fed by NMIs; the words sound wrong in VICE)
setlocal
set NAME=vezerk64_real
call "%~dp0build.bat" -D REALMV %*
