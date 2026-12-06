@echo off
rem Construit dist\excel2suso\ : excel2suso.exe (application) et excel2suso_cli.exe (ligne de commande),
rem puis dist\excel2suso-windows.zip, pret a diffuser.
rem Il suffit de double-cliquer sur ce fichier (Python 3.10 ou plus doit etre installe, avec acces a Internet).
setlocal
cd /d "%~dp0\.."
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% --version >nul 2>nul || (
    echo Python est introuvable. Installez-le depuis https://www.python.org/downloads/
    echo en cochant "Add python.exe to PATH", puis relancez ce fichier.
    goto erreur
)
if not exist .venv-build (
    %PY% -m venv .venv-build || goto erreur
)
call .venv-build\Scripts\activate.bat || goto erreur
python -m pip install --upgrade pip || goto erreur
python -m pip install -r requirements.txt keyring ctranslate2 sentencepiece pyinstaller || goto erreur
pyinstaller --noconfirm --clean --distpath dist --workpath build windows\excel2suso.spec || goto erreur
copy /y README.md dist\excel2suso\LISEZMOI.md >nul
if exist dist\excel2suso-windows.zip del dist\excel2suso-windows.zip
powershell -NoProfile -Command "Compress-Archive -Path dist\excel2suso -DestinationPath dist\excel2suso-windows.zip" || goto erreur
echo.
echo Termine :
echo   dist\excel2suso\excel2suso.exe       (application)
echo   dist\excel2suso-windows.zip          (a diffuser : tout le dossier, l'exe seul ne suffit pas)
if "%CI%"=="" pause
exit /b 0
:erreur
echo.
echo ECHEC de la construction (voir les messages ci-dessus).
if "%CI%"=="" pause
exit /b 1
