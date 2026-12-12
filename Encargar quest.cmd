@echo off
cd /d "%~dp0"
python -B -m bot.quest_by_name --visible
pause
