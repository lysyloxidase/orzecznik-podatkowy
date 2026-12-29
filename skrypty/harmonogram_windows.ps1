$ErrorActionPreference = 'Stop'
$Skrypt = Join-Path $PSScriptRoot 'synchronizacja_nsa.ps1'
$Akcja = New-ScheduledTaskAction -Execute (Get-Command powershell.exe).Source -Argument ('-NoProfile -File "' + $Skrypt + '"')
$Czas = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Thursday -At 9am
$Ustawienia = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'Orzecznik Podatkowy - synchronizacja NSA' -Action $Akcja -Trigger $Czas -Settings $Ustawienia -Force
