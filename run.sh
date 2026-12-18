#!/usr/bin/env bash
set -e

if [ ! -d ".venv" ]; then
  echo "Creating Python virtual environment (.venv)..."
  python3 -m venv .venv
fi

source .venv/bin/activate
pip install --upgrade pip -q
pip install -r backend/requirements.txt -q

echo "Starting AccessUA Nigeria Full-Stack Server at http://127.0.0.1:8000 ..."
echo "Interactive OpenAPI Docs available at http://127.0.0.1:8000/docs"
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
