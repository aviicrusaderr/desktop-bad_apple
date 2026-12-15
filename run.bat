@echo off
pip freeze > requirements.txt
py -3.14 "main.py"
if %errorlevel% neq 0 pause
