@echo off
title StudyHub - Backend (Django)
cd /d "%~dp0backend"
echo Iniciando backend em http://127.0.0.1:8000 ...
"%~dp0venv\Scripts\python.exe" manage.py runserver
pause
