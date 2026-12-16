@echo off
REM Gera dist\OsMaker.exe (arquivo unico, roda sem Python) e o arquivo de conferencia .sha256
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name OsMaker --icon osmaker\recursos\icone.ico --add-data "osmaker\recursos;osmaker\recursos" main.py
powershell -NoProfile -Command "$h=(Get-FileHash dist\OsMaker.exe -Algorithm SHA256).Hash.ToLower(); Set-Content -Encoding ascii -NoNewline dist\OsMaker.exe.sha256 \"$h  OsMaker.exe\""
echo.
echo Pronto: dist\OsMaker.exe e dist\OsMaker.exe.sha256
echo Para atualizar por pendrive, copie os DOIS arquivos.
pause
