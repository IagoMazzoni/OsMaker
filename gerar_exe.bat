@echo off
REM Gera um executavel unico (dist\OsMaker\OsMaker.exe) que roda sem Python instalado.
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --windowed --name OsMaker main.py
echo.
echo Pronto: copie a pasta dist\OsMaker para o computador da oficina.
pause
