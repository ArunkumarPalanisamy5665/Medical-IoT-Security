# HANDOFF — Medical IoT Security Assessment Framework

## Objective & Scope
Software-based, locally executable Medical IoT (IoMT) cybersecurity analytics framework using real public datasets (`CICIoMT2024` subset), leakage-free ML (`LR`, `DT`, `RF`, `XGBoost`), calibrated 0–100 heuristic risk scoring, SHAP XAI, dark-NIDS Streamlit UI, and CSV/PDF reporting. No hardware, paid APIs, or clinical risk claims.

## Current State
- **ML Correctness Audit (`fix/ml-correctness-audit` branch):**
  - **Calibration (`src/model_training.py`):** Replaced broken `cv="prefit"` with `FrozenEstimator(estimator)` inside `CalibratedClassifierCV(..., method="sigmoid")` (no silent exception swallowing), fitted on a dedicated `10%` calibration split (`X_cal`, `3,418` rows) separate from validation (`X_val`, `5,128` rows) and test (`X_test`, `5,129` rows). All 8 served models verified as `CalibratedClassifierCV` wrapping `FrozenEstimator`.
  - **Per-Category Chronological Split & Port Exclusion (`src/data_loader.py`, `src/preprocessing.py`):** Added `Src Port` and `Dst Port` to `IDENTIFIER_COLUMNS` (77 features); implemented per-category chronological `60/10/15/15` splitting using parsed `Timestamp` (`20,514` Train / `3,418` Cal / `5,128` Val / `5,129` Test from `34,189` deduplicated rows); persisted `models/heldout_test_manifest.csv` loaded by `src/replay_engine.py`.
  - **Single-vs-Batch Risk Consistency (`src/preprocessing.py`, `src/prediction.py`):** Computed `train_norm_p99 = 11.868932` strictly on `X_train`, persisted in `models/preprocessor.joblib`, and reused for single, batch, and replay predictions.
  - **Logistic Regression & Multiclass XGBoost (`src/preprocessing.py`, `src/model_training.py`):** Added `FunctionTransformer(np.arcsinh)` + `StandardScaler()` after `RobustScaler` (`LR` multiclass ROC-AUC `0.5133` -> `0.7956`, binary ROC-AUC `0.5469` -> `0.8126`) and passed `compute_sample_weight("balanced", y_train)` to multiclass XGBoost.
  - **Removed Misleading Chart (`api/routers/dashboard.py`, `frontend/src/pages/OverviewPage.tsx`, `views/overview_dashboard.py`):** Removed arbitrary CSV row-order `segment_trend` chart and replaced with verified class distribution.
  - **Verification:** `22/22` `pytest` tests passed; `tsc -b && vite build` passed; `scripts/qa_react_playwright.py` passed (`0` console/page errors, Desktop/Tablet/Mobile); clean ZIP install in `/tmp/mlproject_zip_full_verify` with Python 3.12 passed (`pip install -r requirements.txt`, `uvicorn`, initial admin setup, demo/single inference, SSE replay, and PDF export).
- **Complete & Verified (Phases 0–9 — React + FastAPI SaaS + Streamlit Fallback):**
  - **Backend (`api/`):** FastAPI REST + SSE streaming (`api/main.py`, `api/deps.py`, `api/state.py`, `api/routers/{auth,dashboard,datasets,models,predict,replay,xai_reports_users}.py`) reusing 100% of `src/` ML, Replay, SHAP, Risk, Report, and Auth/RBAC engines.
  - **Security:** `HttpOnly` `iomt_session` cookie + double-submit `iomt_csrf` header, `Argon2id` password hashing, 5-attempt lockout, parameterized SQLite (`users`, `sessions`, `audit_logs`, `subscriptions`, `usage_metrics`), CSV formula-injection sanitization, path-traversal checks, and server-side `Admin` / `Security Analyst` RBAC.
  - **Frontend (`frontend/`):** React 19 + Vite + TypeScript + Tailwind CSS + Lucide React + Apache ECharts + Zustand + Axios + TanStack Query. Includes Adaptive **Obsidian Dark** (`#060913`) & **Slate Light** (`#F8FAFC`) themes, Public Landing (`/`), Simulated Pricing (`/pricing`), First-Run Admin Setup / Login (`/login`), and all SOC views (`/app/{overview,replay,predict,models,xai,reports,datasets,preprocessing,users,settings}`).
  - **Commercial Layer (`src/billing_service.py`):** Simulated `Starter`, `Pro SOC`, and `Enterprise` plans with atomic SQLite monthly quota metering and idempotency deduplication.
  - **Tests & QA:** `pytest -v` (`18 passed` in `10.00s`); `tsc --noEmit` + `vite build` (`0` errors); Playwright E2E QA (`http://127.0.0.1:8000`, `0` console/page errors, Desktop `1440x900`, Tablet `768x1024`, Mobile `390x844`, Dark & Light themes, SSE replay, PDF download, Analyst RBAC).
  - **Fallback:** `app.py` (Streamlit on `:8501`) preserved via `./start.sh --streamlit`.

## Key Files
- `app.py`, `.streamlit/config.toml`, `config/settings.py`, `components/{theme.py,charts.py}`
- `views/{overview_dashboard,dataset_management,preprocessing_studio,model_training_lab,threat_prediction,explainable_ai_view,security_reports}.py`
- `src/{data_loader,preprocessing,feature_selection,model_training,model_evaluation,prediction,risk_assessment,explainable_ai,report_generator}.py`
- `scripts/{download_dataset,train_pipeline,generate_academic_deliverables,qa_playwright_verify}.py`
- `tests/`, `models/`, `datasets/raw/CICIoMT2024_dataset.csv`, `documentation/`, `start.sh`, `start.bat`
- Reports: `FINAL_DELIVERY_CHECKLIST.md`, `FINAL_QA_REPORT.md`, `FINAL_ISSUE_RESOLUTION_REPORT.md`

## Decisions & Reasons
- **Python 3.12 `.venv` + `brew install libomp`:** System Python 3.15 lacked ML wheels; `xgboost` on macOS required `libomp`.
- **`views/` instead of `pages/`:** Streamlit auto-runs `pages/*.py` as standalone scripts; moving to `views/` restored custom sidebar navigation.
- **`st.container(border=True)`:** Replaced raw HTML `<div class="nids-card">` wrappers that caused empty boxes above charts.
- **Dataset (`35,530` -> `35,513` net, `24,859`/`5,327`/`5,327` split):** Streamed from `somnath0100/CICIoMT2024Small` for 8 GB RAM safety; stratified split & `Dst Port` leakage limitations documented.

## Failed Attempts & Blockers
- `chrome_devtools` MCP unavailable -> resolved via Playwright Chromium (`scripts/qa_playwright_verify.py`).
- Earlier `preprocessor.joblib` (`35` features) vs `XGBoost` (`40` features) mismatch -> synced default to `40` and re-ran `scripts/train_pipeline.py`.

## Exact Next Steps (If Resuming)
1. Review [REFERENCE_PROJECT_ANALYSIS.md](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/REFERENCE_PROJECT_ANALYSIS.md) and approve P0/P1/P2 roadmap before modifying application source code.
2. Upon approval, implement **P0** (cache model/preprocessor loading in `src/prediction.py`), **P1** (Recorded Dataset Replay Simulation using held-out `CICIoMT2024` test split), and **P2** (SQLite + Argon2id User Management, RBAC for `Admin`/`Security Analyst`, and Audit Logs).

---

## Reference Repository Analysis & Verification (2026-12-16)
- **Git Checkpoint:** `d6b1871` (`checkpoint: verified baseline before reference repository analysis`) created before analysis; `pytest -v` (`8 passed` in `5.77s`); no application source code modified.
- **Full Report:** [documentation/REFERENCE_PROJECT_ANALYSIS.md](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/REFERENCE_PROJECT_ANALYSIS.md)
- **Baseline Benchmark (`MLProject` on 8 GB RAM Mac, Python 3.12.16):**
  - Held-out test split (`5,327` rows): `115.52 ms` (`46,114.5 rec/s`), Peak RSS `367.9 MB`, Binary accuracy `0.9882`, Multiclass accuracy `0.9649` (two-stage) / `0.9664` (standalone XGBoost).
  - Identified bottleneck: `predict_records()` reloads `.joblib` artifacts from disk on every call (`32.74 ms` mean single-record latency vs `~1–3 ms` when cached).
- **Reference Repository Execution Results (`/tmp/ml_ref_repos/`):**
  1. `Sevdeilge/ML-Based-Real-Time-IoMT-IDS` (MIT): Failed initially (`ModuleNotFoundError: No module named 'xgboost'` missing from `requirements.txt`). With `xgboost` installed, `XGBClassifier` (21 features, 18 classes) loaded (+32.09 MB RSS, `1.227 ms` single-row), but `src/feature_engine.py` synthesizes `Duration=0.123` and modulo `Rate`/`Srate`/`Tot_size`/`Number`, and `src/real_time_ids.py` hardcodes Windows `tshark.exe`.
  2. `strongsuman/NIDS` (No `LICENSE` file): Failed on `scikit-learn 1.10.0` (`Tree.__cinit__` TypeError). With pinned `scikit-learn==1.9.0`, `RandomForestClassifier` (47 CICIDS2017 enterprise features, 15 classes) loaded (+147.22 MB RSS, `64.242 ms` / 100 rows), but its `SyntheticTrafficSimulator` predicted `BENIGN` for **100/100** generated flows (0% attack recall).
  3. `TATU-hacker/Real-Time-Intrusion-Detection-in-IoT-Networks` (Apache-2.0): Academic paper companion with 3 `.ipynb` notebooks only; references `/kaggle/input/svagdataset/...` (~7 GB not included), no saved models, no `requirements.txt`. Cannot execute out-of-the-box.
- **Pending Approval Items:**
  - **P0 (2–3h):** In-memory caching of preprocessing bundle & models in `src/prediction.py`.
  - **P1 (6–8h):** Hardware-free **Recorded Dataset Replay Simulation** (`views/dataset_replay.py`) using held-out `CICIoMT2024` test records (Start/Pause/Resume/Stop/Reset, scenario filter, live accuracy/charts, SHAP, defensive controls, CSV/PDF export).
  - **P2 (8–12h):** SQLite + `argon2-cffi` **User Management & Server-Side RBAC** (`Admin` and `Security Analyst`, session TTL, 5-attempt lockout, first-run Admin setup, `audit_logs`).
- **Known Limitations & Blockers:**
  - Do not copy code from Repo 2 (unlicensed, CICIDS2017 mismatch, broken synthetic generator) or Repo 1's `feature_engine.py` (synthetic modulo features).
  - Repo 3's `98.93%` / `12.97 ms` paper metrics remain unverified locally due to missing Kaggle dataset and weights.
  - Application source code (`app.py`, `src/`, `views/`) remains untouched at checkpoint `d6b1871` pending user approval.

## Commands
```bash
source .venv/bin/activate
pytest -v                                  # 8 passed
python scripts/train_pipeline.py           # Retrain models + SHAP
./start.sh                                 # Launch http://localhost:8501
python scripts/qa_playwright_verify.py     # Full Chromium QA + screenshots
```
