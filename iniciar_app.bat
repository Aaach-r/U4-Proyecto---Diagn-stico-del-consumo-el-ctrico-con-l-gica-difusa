@echo off
cd /d "%~dp0"
echo Iniciando aplicacion de Diagnostico del Consumo Electrico con Logica Difusa...
".venv\Scripts\streamlit.exe" run app.py --theme.base light
pause
