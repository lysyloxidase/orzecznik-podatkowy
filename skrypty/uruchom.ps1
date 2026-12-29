param([int]$Port = 8765, [switch]$Otworz)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (-not (Test-Path .\.venv\Scripts\orzecznik.exe)) { throw 'Najpierw uruchom skrypty\instalacja.ps1.' }
$Argumenty = @('uruchom', '--port', $Port)
if ($Otworz) {
    $Argumenty += '--otworz'
}
& .\.venv\Scripts\orzecznik.exe @Argumenty
exit $LASTEXITCODE
