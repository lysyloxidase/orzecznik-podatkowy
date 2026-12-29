param([double]$LimitGiB = 0)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$argumenty = @('synchronizuj')
if ($LimitGiB -gt 0) {
    $argumenty += '--limit-gib'
    $argumenty += $LimitGiB.ToString([Globalization.CultureInfo]::InvariantCulture)
}
& .\.venv\Scripts\orzecznik.exe @argumenty
exit $LASTEXITCODE
