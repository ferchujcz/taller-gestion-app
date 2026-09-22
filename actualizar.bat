@echo off
echo ===================================================
echo   ACTUALIZANDO SISTEMA TALLER 360...
echo ===================================================
call venv\Scripts\activate
echo Instalando y actualizando librerias...
pip install -r requirements.txt
echo.
echo Actualizacion finalizada con exito!
pause
