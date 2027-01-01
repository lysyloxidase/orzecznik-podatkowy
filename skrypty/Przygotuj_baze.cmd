@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist "nsa-pelna.tgz" (
  echo Brakuje nsa-pelna.tgz w folderze programu.
  pause
  exit /b 1
)
if not exist "nsa-przyrost.tgz" (
  echo Brakuje nsa-przyrost.tgz w folderze programu.
  pause
  exit /b 1
)
for %%F in ("nsa-pelna.tgz") do if not "%%~zF"=="9139929521" (
  echo Plik nsa-pelna.tgz ma nieprawidlowy rozmiar. Pobierz go ponownie z NSA.
  pause
  exit /b 1
)
for %%F in ("nsa-przyrost.tgz") do if not "%%~zF"=="16504689" (
  echo Plik nsa-przyrost.tgz ma nieprawidlowy rozmiar. Pobierz go ponownie z NSA.
  pause
  exit /b 1
)

echo Import pelnej bazy NSA. To moze potrwac wiele godzin.
"%~dp0Orzecznik-Import.exe" importuj "%~dp0nsa-pelna.tgz" --wydanie 2026-12-23 --adres "https://baza-orzeczenia.nsa.gov.pl/2026-12-23_pe%%C5%%82na_baza.tgz"
if errorlevel 1 goto blad

echo Import przyrostu NSA.
"%~dp0Orzecznik-Import.exe" importuj "%~dp0nsa-przyrost.tgz" --wydanie 2026-12-30 --adres "https://baza-orzeczenia.nsa.gov.pl/2026-12-30_przyrost.tgz"
if errorlevel 1 goto blad

echo Baza NSA jest gotowa. Uruchamiam czat.
start "" "%~dp0Orzecznik.exe"
exit /b 0

:blad
echo Import zostal przerwany. Pozostaw pliki i uruchom Przygotuj_baze.cmd ponownie.
pause
exit /b 1
