@echo off
setlocal
cd /d "%~dp0.."

REM GridMind AI - Pipeline diario
REM Ejecucion prevista: 02:00 (hora peninsular española)
REM La hora la configura el Programador de tareas de Windows.

if not exist "data\processed\reports" mkdir "data\processed\reports"

python -u scripts\pipeline.py --sin-retencion >> data\processed\reports\pipeline_programado.log 2>&1

exit /b %ERRORLEVEL%