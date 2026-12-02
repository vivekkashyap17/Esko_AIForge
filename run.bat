@echo off
REM Start RevBrief AI locally: backend on :8000, frontend on :5173 (if frontend\ exists).
setlocal
cd /d "%~dp0"

if not exist .env (
  copy .env.example .env >nul
  echo Created .env from .env.example - add your API key.
)

cd backend
if not exist .venv (
  echo Creating backend\.venv ...
  python -m venv .venv
  .venv\Scripts\python -m pip install -q --upgrade pip
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
start "RevBrief backend" cmd /k ".venv\Scripts\uvicorn app.main:app --reload --port 8000"
cd ..

if exist frontend\package.json (
  cd frontend
  if not exist node_modules call npm install
  start "RevBrief frontend" cmd /k "npm run dev"
  cd ..
  echo Frontend: http://localhost:5173
)
echo Backend:  http://localhost:8000/docs
endlocal
