# Fast API startup - activates environment and runs API directly
$env:CONDA_PREFIX = "C:\Users\zeineb.romdhana\anaconda3\envs\receipt-intelligence"
$env:PATH = "$env:CONDA_PREFIX;$env:CONDA_PREFIX\Library\mingw-w64\bin;$env:CONDA_PREFIX\Library\usr\bin;$env:CONDA_PREFIX\Library\bin;$env:CONDA_PREFIX\Scripts;$env:PATH"

Set-Location "C:\Users\zeineb.romdhana\Desktop\Bilingual Receipt Intelligence System"

Write-Host "🚀 Starting Receipt Intelligence API..." -ForegroundColor Cyan
& python scripts/run_api.py
