@echo off
REM Entry point of the hourly task AriakeMonitor_Collect. Running it by hand does the same.
REM
REM This file is ASCII only on purpose: cmd.exe mis-reads batch files that mix
REM "chcp 65001" with multibyte text (it loses its line position and splits lines),
REM which made the first version die before reaching python. Japanese notes are in
REM local\refresh.py and HANDOVER.md.
REM
REM PYTHONUTF8=1: under Task Scheduler stdout is cp932, so Japanese or symbols in
REM print() can raise UnicodeEncodeError. Fixing UTF-8 also keeps refresh.log UTF-8.
set PYTHONUTF8=1
cd /d "%~dp0.."

REM Keep one old generation when the log passes 5 MB. Guarded with "exist" because
REM %%~zA expands to nothing for a missing file and the bare "if" is a syntax error.
if exist local\refresh.log for %%A in (local\refresh.log) do if %%~zA GTR 5000000 move /y local\refresh.log local\refresh.log.1 >nul

python local\refresh.py --push --auto-render >> local\refresh.log 2>&1
