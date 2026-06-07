@echo off
REM Fast API startup - avoids conda run overhead
cd /d "C:\Users\zeineb.romdhana\Desktop\Bilingual Receipt Intelligence System"
call conda activate receipt-intelligence
python scripts/run_api.py
pause
