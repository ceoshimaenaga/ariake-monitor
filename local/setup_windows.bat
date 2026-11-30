@echo off
chcp 65001 >nul
REM ============================================================
REM  有明 混雑マップ ローカル運用セットアップ (Windows / RTX機)
REM  ・必要なものを入れる
REM  ・毎時の収集をタスクに登録する
REM  ※ 管理者権限は要りません (自分のアカウントのタスクとして登録する)
REM ============================================================
setlocal
set DIR=%~dp0..
pushd "%DIR%"
set DIR=%CD%
echo インストール先: %DIR%
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [エラー] python が PATH にありません。
  echo          https://www.python.org/downloads/ から入れて、
  echo          インストール時に "Add python.exe to PATH" にチェックしてください。
  pause & popd & exit /b 1
)

echo --- ライブラリを入れます
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt
if errorlevel 1 (echo [エラー] pip install に失敗しました & pause & popd & exit /b 1)

echo.
echo --- ブラウザを入れます (イベント表の読み取り用。初回のみ数分かかります)
REM 置き場はリポジトリ内の .playwright (理由は ariake\render.py の冒頭)
set PLAYWRIGHT_BROWSERS_PATH=%DIR%\.playwright
python -m pip install playwright
python -m playwright install chromium
if errorlevel 1 (echo [警告] ブラウザの導入に失敗しました。--render なしなら動きます)

echo.
echo --- 毎時の収集をタスクに登録します (毎時37分)
powershell -NoProfile -ExecutionPolicy Bypass -File local\register_task.ps1
if errorlevel 1 (echo [警告] タスクの登録に失敗しました)

echo.
echo --- 初回の収集を今すぐ実行して GitHub に反映します
set PYTHONUTF8=1
python local\refresh.py --render --push
echo.
echo ============================================================
echo  セットアップ完了
echo.
echo   手元で見る      local\serve.bat
echo   公開する        local\publish.bat   (cloudflared が要ります)
echo   手動で更新      python local\refresh.py --push
echo   ログ            local\refresh.log
echo   タスク確認      schtasks /Query /TN AriakeMonitor_Collect /V /FO LIST
echo ============================================================
pause
popd
