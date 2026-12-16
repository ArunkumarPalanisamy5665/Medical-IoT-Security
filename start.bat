@echo off
echo === Medical IoT Security Assessment Framework (Windows) ===

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\pip.exe install -r requirements.txt
)

if not exist "models\evaluation_summary.json" (
    echo Pre-trained models not found. Downloading dataset and running training pipeline...
    .venv\Scripts\python.exe scripts\download_dataset.py
    .venv\Scripts\python.exe scripts\train_pipeline.py
)

if "%~1"=="--streamlit" (
    echo Launching Streamlit fallback dashboard at http://localhost:8501 ...
    .venv\Scripts\streamlit.exe run app.py --server.port 8501
    exit /b 0
)

if not exist "frontend\dist\index.html" (
    echo Building React production bundle...
    pushd frontend
    if not exist "node_modules" call npm install
    call npm run build
    popd
)

echo Launching Medical IoT Security Assessment SaaS at http://localhost:8000 ...
.venv\Scripts\uvicorn.exe api.main:app --host 127.0.0.1 --port 8000
