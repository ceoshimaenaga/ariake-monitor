# 毎時の収集タスク AriakeMonitor_Collect を登録する (再実行すると上書き)。
# setup_windows.bat から呼ばれる。管理者権限は要らない。
#
# 毎時 37 分にしてあるのは、クラウド (collect.yml) の毎時 7 分と同じ時刻に
# ariake.json を送り合わないため。クラウドを止めた後もそのままでよい。
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$bat  = Join-Path $root "local\collect_hourly.bat"
$name = "AriakeMonitor_Collect"

schtasks /Create /F /TN $name /SC HOURLY /ST 00:37 /TR "cmd /c `"`"$bat`"`"" | Out-Null
if (-not $?) { throw "schtasks /Create に失敗" }

# 寝ていた・落ちていた間の回は起きたときに 1 回だけ取り返す。
# 1 回の実行は 1 時間で打ち切る (Playwright が固まったときの保険)。
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew
Set-ScheduledTask -TaskName $name -Settings $settings | Out-Null

$i = Get-ScheduledTaskInfo -TaskName $name
Write-Output ("[OK] {0} を登録しました。次回: {1}" -f $name, $i.NextRunTime)
