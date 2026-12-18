@echo off
IF NOT EXIST ".venv" (
    echo Creating Python virtual environment...
    python -m venv .venv
)
call .venv\Scripts\activate
pip install -r backend\requirements.txt
echo Starting AccessUA Nigeria Full-Stack Server at http://127.0.0.1:8000 ...
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
