# Installation Guide — Medical IoT Security Assessment Framework

## Prerequisites

- **Operating System:** macOS (Apple Silicon / Intel), Linux, or Windows 10/11
- **Python:** Python `3.11` or `3.12` (recommended for prebuilt `shap`, `xgboost`, and `scikit-learn` wheels)
- **RAM:** 8 GB minimum
- **macOS OpenMP Runtime (for XGBoost):**
  ```bash
  brew install libomp
  ```

## Step-by-Step Setup

1. **Create and Activate Virtual Environment:**
   - macOS/Linux:
     ```bash
     python3.12 -m venv .venv
     source .venv/bin/activate
     ```
   - Windows (PowerShell/CMD):
     ```bat
     python -m venv .venv
     .venv\Scripts\activate
     ```

2. **Install Dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. **Acquire Dataset (if not already in `datasets/raw/`):**
   ```bash
   python scripts/download_dataset.py
   ```
   Or place the `CICIoMT2024` CSV file (`CICIoMT2024_dataset.csv`) into `datasets/raw/`.

4. **(Optional) Retrain Models from Scratch:**
   Pre-trained models and evaluation artifacts are already included in `models/`. To retrain:
   ```bash
   python scripts/train_pipeline.py
   ```

5. **Run Tests & Launch Dashboard:**
   ```bash
   pytest -v
   streamlit run app.py --server.port 8501
   ```

6. **First-Run Authentication Setup:**
   - On first launch (when `data/iomt_security.db` has no users), the UI presents the **Initial Administrator Setup** form to create your Admin account.
   - Optionally, for headless/automated setups, set `IOMT_ADMIN_USER` and `IOMT_ADMIN_PASSWORD` (minimum 8 characters) in the environment before launching Streamlit.
