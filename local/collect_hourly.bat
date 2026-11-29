@echo off
chcp 65001 >nul
REM 毎時タスク AriakeMonitor_Collect から呼ばれる。手で叩いても同じ。
REM
REM PYTHONUTF8: タスクスケジューラ経由だと標準出力が cp932 になり、
REM 日本語や記号の print で UnicodeEncodeError を起こしうるので UTF-8 に固定する。
REM (local\refresh.log も UTF-8 で書かれる)
set PYTHONUTF8=1
cd /d "%~dp0.."

REM ログが 5MB を超えたら 1 世代だけ取り置く (無限に育てない)
for %%A in (local\refresh.log) do if %%~zA GTR 5000000 move /y local\refresh.log local\refresh.log.1 >nul

python local\refresh.py --push --auto-render >> local\refresh.log 2>&1
