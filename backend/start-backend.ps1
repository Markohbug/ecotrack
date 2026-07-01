Write-Host "Starting EcoTrack FastAPI backend..."
uvicorn src.main:app --reload --host 0.0.0.0 --port 5000
