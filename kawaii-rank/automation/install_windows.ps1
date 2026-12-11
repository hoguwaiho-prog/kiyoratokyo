# Windows：毎日 9:17 に /gsc-pull と同じ処理を自動で動かす（タスクスケジューラに登録）。
# 実行方法（PowerShell で）： powershell -ExecutionPolicy Bypass -File automation\install_windows.ps1
# パソコンが止まっていて時刻を過ぎた場合は、次に起動したときに実行されます。
$bat = Join-Path $PSScriptRoot "run_gsc_pull.bat"
$action  = New-ScheduledTaskAction -Execute $bat
$trigger = New-ScheduledTaskTrigger -Daily -At 9:17
$setting = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries
Register-ScheduledTask -TaskName "KawaiiGscPull" -Action $action -Trigger $trigger -Settings $setting -Force | Out-Null
Write-Host "登録しました。毎日 9:17 に自動で取得します。"
Write-Host "今すぐ試すには： Start-ScheduledTask -TaskName KawaiiGscPull"
Write-Host "やめるには：     Unregister-ScheduledTask -TaskName KawaiiGscPull -Confirm:`$false"
