@echo off
cd /d %~dp0
python -c "import cadquery" 2>nul || python -m pip install cadquery
python generator.py %*
pause
