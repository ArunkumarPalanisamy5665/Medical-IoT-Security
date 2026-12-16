#!/usr/bin/env bash
set -euo pipefail

echo "=== Medical IoT Security Assessment Framework (macOS / Linux) ==="

if ! command -v python3.12 >/dev/null 2>&1 && ! command -v python3 >/dev/null 2>&1; then
  echo "Error: Python 3.11+ is required."
  exit 1
fi

PY_BIN="$(command -v python3.12 || command -v python3)"

if [ ! -d ".venv" ]; then
  echo "Creating Python virtual environment..."
  "$PY_BIN" -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt
fi

if [ ! -f "models/evaluation_summary.json" ]; then
  echo "Pre-trained models not found. Downloading dataset & training pipeline..."
  .venv/bin/python scripts/download_dataset.py
  .venv/bin/python scripts/train_pipeline.py
fi

MODE="${1:-production}"

if [ "$MODE" = "--streamlit" ]; then
  echo "Launching Streamlit fallback dashboard at http://localhost:8501 ..."
  exec .venv/bin/streamlit run app.py --server.port 8501
fi

if [ "$MODE" = "--dev" ]; then
  if ! command -v npm >/dev/null 2>&1; then
    echo "Error: Node.js / npm is required for --dev mode."
    exit 1
  fi
  if [ ! -d "frontend/node_modules" ]; then
    (cd frontend && npm install)
  fi
  echo "Starting FastAPI backend (http://127.0.0.1:8000) & Vite dev server (http://localhost:5173)..."
  .venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000 &
  API_PID=$!
  trap 'kill $API_PID 2>/dev/null || true' EXIT INT TERM
  cd frontend && npm run dev -- --port 5173
  exit 0
fi

if [ ! -f "frontend/dist/index.html" ]; then
  if command -v npm >/dev/null 2>&1; then
    echo "Building React production bundle..."
    (cd frontend && ([ -d node_modules ] || npm install) && npm run build)
  else
    echo "Error: frontend/dist not found and npm is not installed. Run './start.sh --streamlit' for fallback."
    exit 1
  fi
fi

echo "Launching Medical IoT Security Assessment SaaS at http://localhost:8000 ..."
exec .venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000
