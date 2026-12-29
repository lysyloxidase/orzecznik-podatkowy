$ErrorActionPreference = 'Stop'
$Pulpit = [Environment]::GetFolderPath('Desktop')
$Powloka = New-Object -ComObject WScript.Shell
$Skrot = $Powloka.CreateShortcut((Join-Path $Pulpit 'Orzecznik Podatkowy.lnk'))
$Skrot.TargetPath = (Get-Command powershell.exe).Source
$Skrot.Arguments = '-NoProfile -File "' + (Join-Path $PSScriptRoot 'uruchom.ps1') + '" -Otworz'
$Skrot.WorkingDirectory = Split-Path $PSScriptRoot
$Skrot.Description = 'Uruchom lokalny Orzecznik Podatkowy'
$Skrot.Save()
