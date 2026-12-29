$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$Sprawdz = 'import sys; sys.exit(not (3,12) <= sys.version_info[:2] < (3,15))'
$Interpreter = $null
$Wersja = @()
foreach ($Kandydat in @(Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue)) {
    & $Kandydat.Source -c $Sprawdz
    if ($LASTEXITCODE -eq 0) {
        $Interpreter = $Kandydat
        break
    }
}
if (-not $Interpreter) {
    $Launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($Launcher) {
        $Zainstalowane = & $Launcher.Source -0
        foreach ($Numer in @('3.12', '3.13', '3.14')) {
            if ($Zainstalowane -match ('^\s*-(?:V:)?' + [regex]::Escape($Numer) + '(?:-\w+)?(?:\s|$)')) {
                $Interpreter = $Launcher
                $Wersja = @("-$Numer")
                break
            }
        }
    }
}
if (-not $Interpreter) { throw 'Zainstaluj Python 3.12–3.14.' }
& $Interpreter.Source @Wersja -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Nie udało się utworzyć środowiska Pythona.' }
& .\.venv\Scripts\python.exe -m pip install -c zaleznosci.txt -e .
if ($LASTEXITCODE -ne 0) { throw 'Instalacja pakietu nie powiodła się.' }
& .\.venv\Scripts\orzecznik.exe sprawdz
if ($LASTEXITCODE -ne 0) { throw 'Diagnostyka nie powiodła się.' }
