@echo off
echo Starting ERS Digital Twin Backend...
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
pause
