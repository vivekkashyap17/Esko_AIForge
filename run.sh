#!/usr/bin/env bash
# Start RevBrief AI locally: backend on :8000, frontend on :5173 (if frontend/ exists).
# Usage: ./run.sh            (Ctrl+C stops both)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example — add your API key."; }

cd backend
if [ ! -d .venv ]; then
  echo "Creating backend/.venv …"
  python3 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
fi
.venv/bin/uvicorn app.main:app --reload --port 8000 &
BACK_PID=$!
cd "$ROOT"

FRONT_PID=""
if [ -f frontend/package.json ]; then
  cd frontend
  [ -d node_modules ] || npm install
  npm run dev &
  FRONT_PID=$!
  cd "$ROOT"
fi

trap 'kill $BACK_PID $FRONT_PID 2>/dev/null || true' EXIT INT TERM
echo "Backend:  http://localhost:8000/docs"
[ -n "$FRONT_PID" ] && echo "Frontend: http://localhost:5173"
wait
