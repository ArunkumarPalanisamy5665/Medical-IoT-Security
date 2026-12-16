# Reference Project Analysis & Architecture Recommendations

**Project:** Medical IoT Security Assessment Framework (`MLProject`)  
**Date:** 2026-12-16  
**Environment:** macOS 26.6 (Build 25G72), 8 GB RAM (`8,589,934,592` bytes), Python `3.12.16` (`.venv`), Git Checkpoint `d6b1871`  
**Status:** Analysis Complete — Awaiting Approval Before Any Source Code Changes

---

## 1. Executive Summary

This report evaluates three public GitHub intrusion detection repositories against our existing **Medical IoT Security Assessment Framework** (`MLProject`):

1. **`Sevdeilge/ML-Based-Real-Time-IoMT-IDS`** (Repo 1)
2. **`strongsuman/NIDS`** (Repo 2)
3. **`TATU-hacker/Real-Time-Intrusion-Detection-in-IoT-Networks`** (Repo 3)

### Key Findings
- **Our Existing Framework (`MLProject`) is Substantially More Complete & Methodologically Sound:** All 9 modules across 7 Streamlit views, `pytest -v` (`8 passed` in `5.77s`), genuine held-out `CICIoMT2024` inference (`98.82%` binary accuracy, `96.49%` two-stage multiclass accuracy, `46,114.5 rec/s` batch throughput, `367.9 MB` peak RSS), SHAP explainability, calibrated 0–100 cybersecurity risk scoring, and CSV/PDF reporting already work out-of-the-box on an 8 GB RAM Mac.
- **Reference Repo Execution Reality:**
  - **Repo 1** fails to load out-of-the-box (`ModuleNotFoundError: No module named 'xgboost'` — omitted from `requirements.txt`). Once `xgboost` is added, its `XGBClassifier` loads (+32.09 MB RSS), but its live `FeatureBuilder` (`src/feature_engine.py`) synthesizes `Duration = 0.123`, `Rate`, `Srate`, `Tot_size % 5000`, and `Number % 100` instead of computing real flow features, and `src/real_time_ids.py` hardcodes Windows `tshark.exe`.
  - **Repo 2** fails to load on `scikit-learn 1.10.0` (`TypeError: __cinit__() takes exactly 4 positional arguments (3 given)` in `sklearn/tree/_tree.pyx`). With its pinned `scikit-learn==1.9.0`, the `RandomForestClassifier` loads (+147.22 MB RSS), but it targets enterprise IT traffic (**CICIDS2017**, not IoMT), has **no `LICENSE` file**, and its `SyntheticTrafficSimulator` scored **20/100** (predicting `BENIGN` for all 80 generated attack flows and 20 benign flows).
  - **Repo 3** (Apache-2.0) is an academic paper companion containing **only 3 Jupyter notebooks** referencing `/kaggle/input/svagdataset/...`, with no saved models, no `requirements.txt`, no UI, and no executable Python service. It cannot run out-of-the-box without downloading ~7 GB of Kaggle CSVs and installing PyTorch + `imbalanced-learn`.
- **Two High-Value Gaps Identified in Our Framework:**
  1. **P1 — Recorded Dataset Replay Simulation:** Our `views/threat_prediction.py` currently offers only a static 200-flow sample, CSV upload, and single-record form. Adding an interactive **Recorded Dataset Replay Simulation** using **genuine held-out CICIoMT2024 test records** (with Start/Pause/Resume/Stop/Reset, scenario filters, cached in-memory inference, live charts, SHAP, and report export) will provide a compelling, honest, hardware-free academic demonstration.
  2. **P2 — User Management & Server-Side RBAC:** Adding SQLite-backed authentication (`Argon2id` password hashing, session TTL, login attempt lockout, `Admin` and `Security Analyst` roles, server-side permission checks, and audit logs) will elevate the framework to a complete enterprise-grade cybersecurity demonstration without unnecessary bloat.

---

## 2. Repository Comparison Table

| Dimension | Our Framework (`MLProject`) | Repo 1 (`Sevdeilge/ML-Based-Real-Time-IoMT-IDS`) | Repo 2 (`strongsuman/NIDS`) | Repo 3 (`TATU-hacker/Real-Time-Intrusion-Detection-in-IoT-Networks`) |
| :--- | :--- | :--- | :--- | :--- |
| **License** | Internal / Academic Project | MIT License | **None (All Rights Reserved)** | Apache License 2.0 |
| **Domain & Dataset** | Medical IoT (`CICIoMT2024` subset, 35,513 clean flows) | Medical IoT (`CICIoMT2024` packet/flow 21-feature variant) | Enterprise IT (`CICIDS2017`, 47 features, 15 classes) | Medical IoT (`CICIoMT2024` full Kaggle CSVs) |
| **Execution on 8 GB Mac** | **Runs cleanly** (`8/8` tests pass, UI + inference verified) | **Blocked** without adding missing `xgboost` dep; Windows `tshark.exe` hardcoded | **Blocked** on `sklearn 1.10` (`Tree.__cinit__` ABI error); runs on pinned `sklearn==1.9.0` | **Not runnable** out-of-the-box (Kaggle paths, no models, no `requirements.txt`) |
| **ML Models** | LR, DT, RF, XGBoost (Binary + 6-class) | Single `XGBClassifier` (18-class) | Single `RandomForestClassifier` (15-class) | Offline RF + Online PyTorch LSTM (notebook only) |
| **Feature Extraction** | 79 CICFlowMeter features -> 40 selected (`RobustScaler` + `SelectKBest`) | 21 features; `feature_engine.py` uses hardcoded/modulo formulas | 47 CICIDS2017 features (`StandardScaler`); `SyntheticTrafficSimulator` | Notebook preprocessing of raw Kaggle CSVs |
| **Prediction Mode** | Genuine offline batch & single-record ML inference | FastAPI + Tshark pipe (Windows) + hardcoded `FeatureBuilder` | FastAPI + Scapy / `SyntheticTrafficSimulator` | Notebook offline/streaming simulation |
| **Explainable AI (SHAP)** | **Yes** (Global + per-record `TreeExplainer`/`LinearExplainer`) | No | Yes (`TreeExplainer` in `predictor/predict.py`) | No |
| **Risk Scoring & Controls** | **Yes** (0–100 heuristic score, 4 tiers, IoMT defensive controls) | No (raw label logging only) | Basic severity map (`utils/alert_engine.py`) | No |
| **Dashboard & Reports** | 7-view Dark NIDS Streamlit UI + CSV & PDF reports | Basic 1-page Streamlit (`streamlit-autorefresh` reading `.txt`) | Multi-page Streamlit + FastAPI + SQLite + Docker | None (Jupyter notebooks only) |
| **RBAC / Auth** | Not yet implemented | Not implemented | Not implemented | Not implemented |

---

## 3. Source Code Analysis

### 3.1 Repo 1: `Sevdeilge/ML-Based-Real-Time-IoMT-IDS`
- **Architecture:** `src/real_time_ids.py` spawns `tshark.exe` -> `src/feature_engine.py` (`FeatureBuilder`) -> HTTP `POST` to `src/app.py` (FastAPI) -> appends to `logs/attack_logs.txt` -> `src/dashboard.py` polls the text file every 2 seconds.
- **Critical Code Findings:**
  - `src/feature_engine.py` does **not** compute genuine CICIoMT2024 flow features: `window_duration = 0.123` is hardcoded, `rate = 0.45 + (self.packet_count % 3) * 0.25`, `srate = 12.5 + (pkt_len % 50)`, `Tot_size = float(self.byte_sum % 5000)`, `Number = float(self.packet_count % 100)`, and `HTTP`/`HTTPS`/`SSH` are hardcoded to `0.0`.
  - `src/real_time_ids.py` hardcodes `r"C:\Program Files\Wireshark\tshark.exe"` and a Windows NPF GUID interface.
  - `src/app.py` loads `joblib.load("ids_model.pkl")` from the current working directory instead of `models/ids_model.pkl`, and imports `redis` without using it.
  - `requirements.txt` omits `xgboost` and `pydantic`, causing `ModuleNotFoundError` when unpickling `models/ids_model.pkl`.

### 3.2 Repo 2: `strongsuman/NIDS`
- **Architecture:** `packet_capture/sniffer.py` -> `feature_extraction/flow_extractor.py` -> `predictor/predict.py` (`NIDSPredictor`) -> `utils/alert_engine.py` -> `database/db.py` (SQLite) -> `api/main.py` (FastAPI) + `dashboard/app.py` (Streamlit).
- **Critical Code Findings:**
  - **No `LICENSE` file** in the repository; source code cannot be legally copied or redistributed without permission.
  - **Dataset & Domain Mismatch:** Trained on **CICIDS2017** (47 features, 15 enterprise IT attack classes such as `FTP-Patator`, `Heartbleed`, `Web Attack`). Incompatible with our 79-feature `CICIoMT2024` schema and lacks IoMT-specific categories (`MQTT`, `Spoofing`, `Recon`).
  - **Synthetic Simulator Flaw:** `SyntheticTrafficSimulator._generate_flow_signature()` uses `random.randint(...)` ranges that do not match the trained model's feature distributions (verified empirically below: 0% attack recall).
  - **OS/Dependency Issues:** `requirements.txt` includes `pywinpty==3.0.5` (Windows-only) and pins `scikit-learn==1.9.0`, `numpy==2.4.6`, `pandas==3.0.3`, `xgboost==3.2.0`.

### 3.3 Repo 3: `TATU-hacker/Real-Time-Intrusion-Detection-in-IoT-Networks`
- **Architecture:** Research companion for Kilichev & Kim (*Internet of Things*, Vol. 39, 2026). Contains `Preprocessing_CICIoMT2024.ipynb`, `Offline_RF+Online_LSTM_CICIoMT2024.ipynb`, and `Offline_RF+Online_LSTM_CICIoMT2024+learning.ipynb`.
- **Critical Code Findings:**
  - **Methodological Strengths:** Uses a leakage-resistant three-way split (offline training, validation-time adaptation, held-out testing), computes imputation medians strictly from the offline training split, and monitors drift via Mahalanobis distance + Page–Hinkley testing + entropy-based RF/LSTM switching.
  - **Execution Gaps:** Expects `/kaggle/input/svagdataset/Train/Train` and `Test/Test` directories (not included), provides no `requirements.txt`, no `.py` modules, no saved models, and no UI/reporting layer.

### 3.4 Our Existing Framework (`MLProject`)
- **Architecture:** Clean modular separation across `src/` (9 modules), `views/` (7 views), `components/` (`theme.py`, `charts.py`), `config/settings.py`, and `scripts/`.
- **Strengths:** Leakage-free `RobustScaler` + `SelectKBest(f_classif, k=40)` fitted strictly on the training split (`24,859` train / `5,327` val / `5,327` test after removing 17 duplicates from `35,530` raw rows), 4 models (`LR`, `DT`, `RF`, `XGBoost`) for both Binary and 6-class (`Normal`, `DDoS`, `DoS`, `MQTT`, `Recon`, `Spoofing`) tasks, SHAP (`TreeExplainer`/`LinearExplainer`), 0–100 risk scoring, and CSV/PDF exports.
- **Latency Bottleneck Identified:** `src/prediction.py:predict_records()` currently calls `load_preprocessing_bundle()` and `load_trained_model()` from disk on every invocation, adding ~30 ms overhead per single-record call (`32.74 ms` mean vs ~`1–2 ms` if cached in memory).

---

## 4. Actual Execution Evidence (8 GB RAM Mac)

All tests were executed in isolated Python `3.12.16` environments on macOS 26.6 (8 GB RAM):

| System / Repo | Execution Outcome | Memory (RSS) | Latency & Throughput | Observed Verification Details |
| :--- | :--- | :--- | :--- | :--- |
| **Our `MLProject`** (`.venv`, Python 3.12.16) | **PASS** (`pytest -v`: `8 passed` in `5.77s`) | `367.9 MB` Peak RSS (full test run) | Batch (`5,327` held-out rows): `115.52 ms` (`46,114.5 rec/s`). Single-row (uncached): `32.74 ms` mean (`33.20 ms` p95). | Held-out test accuracy: **0.9882** (Binary), **0.9649** (two-stage Multiclass), **0.9664** (standalone XGBoost Multiclass). |
| **Repo 1 (`repo1_iomt`)** (`/tmp/ml_ref_repos/.venv_test`) | **FAIL** initially (`No module named 'xgboost'`); **PARTIAL PASS** after `pip install xgboost` | `+32.09 MB` RSS delta on model load | Single-row: `1.227 ms`. 1000-row zero-vector batch: `8.302 ms` (`120,446.2 rec/s`). | `XGBClassifier` (21 features, 18 classes). `LabelEncoder` pickled in `sklearn 1.6.1` -> warning on `1.10.0`. Zero-vector predicts `Ping Sweep`. No dataset/eval script. |
| **Repo 2 (`repo2_nids`)** (`/tmp/ml_ref_repos/.venv_test`) | **FAIL** on `sklearn 1.10.0` (`Tree.__cinit__` TypeError); **PASS** model load on pinned `sklearn==1.9.0` | `+147.22 MB` RSS delta on model load | 100-row synthetic batch: `64.242 ms` (`1,556.6 rec/s`). | `RandomForestClassifier` (47 CICIDS2017 features, 15 classes). On 100 flows from its own `SyntheticTrafficSimulator` (20 each of 5 classes), predicted **`BENIGN` for 100/100** (20% match, 0% attack recall). |
| **Repo 3 (`repo3_iot`)** | **BLOCKED** (Not executable out-of-the-box) | N/A | N/A (Paper reports `12.97 ms/sample`, `77.13 samples/s` — unverified locally) | Only 3 `.ipynb` notebooks; requires ~7 GB Kaggle dataset at `/kaggle/input/svagdataset/...`, PyTorch, and `imbalanced-learn`. |

---

## 5. ML Evaluation Results & Methodology Comparison

### 5.1 Our `MLProject` Verified Test-Set Metrics (`models/evaluation_summary.json`, `n=5,327`)
- **Binary Classification (`Normal` vs `Malicious`):**
  - `XGBoost`: Accuracy `0.9882`, Macro F1 `0.9879`, ROC-AUC `0.9992`
  - `Decision Tree`: Accuracy `0.9769`, Macro F1 `0.9764`, ROC-AUC `0.9805`
  - `Random Forest`: Accuracy `0.9747`, Macro F1 `0.9742`, ROC-AUC `0.9981`
  - `Logistic Regression`: Accuracy `0.7663`, Macro F1 `0.7661`, ROC-AUC `0.5469`
- **Multiclass Classification (`Normal`, `DDoS`, `DoS`, `MQTT`, `Recon`, `Spoofing`):**
  - `XGBoost`: Accuracy `0.9664`, Macro F1 `0.9357`, Weighted F1 `0.9664`, ROC-AUC `0.9977`
  - `Random Forest`: Accuracy `0.9551`, Macro F1 `0.9156`, Weighted F1 `0.9565`, ROC-AUC `0.9954`
  - `Decision Tree`: Accuracy `0.9300`, Macro F1 `0.8795`, Weighted F1 `0.9354`, ROC-AUC `0.9716`
  - `Logistic Regression`: Accuracy `0.4276`, Macro F1 `0.1980`, Weighted F1 `0.3610`, ROC-AUC `0.5133`

### 5.2 Methodological Distinctions & Limitations
- **Genuine Offline / Held-Out Inference vs Synthetic Simulation:** Repo 2's `99.80%` reported CICIDS2017 accuracy (`reports/final_model_summary.json`) does **not** transfer to its `SyntheticTrafficSimulator` (which scored 0% attack recall in our test). Metrics across CICIDS2017 (Repo 2), 18-class CICIoMT2024 (Repo 1/3), and 6-class CICIoMT2024 (our project) are **not directly comparable**.
- **Train/Test Separation & Leakage:** Our pipeline deduplicates `35,530 -> 35,513` rows before splitting (`70/15/15` stratified), and fits `SimpleImputer`, `RobustScaler`, and `SelectKBest` strictly on `X_train`. Known limitations already documented in `HANDOFF.md` and `ACADEMIC_REPORT.md` (stratified random splitting of sequential flows and `Dst Port` / `Src Port` inclusion) remain transparently disclosed.

---

## 6. Dataset Replay Simulation Recommendation (Hardware-Free)

### 6.1 Current State
`views/threat_prediction.py` currently provides:
1. Batch CSV upload (`st.file_uploader`) and a static **"Run Demo Batch (200 flows from active dataset)"** button (`sample(n=200, random_state=42)`).
2. Single-Record Interactive Prediction form (top 10 features + training medians).
**It does NOT yet have a time-stepped Dataset Replay Simulation** with Start/Pause/Resume/Stop/Reset controls, scenario filtering, or streaming charts.

### 6.2 Recommended Design: Recorded Dataset Replay Module
- **Data Source Integrity:** Persist the exact held-out test split (`5,327` unseen rows from `CICIoMT2024_dataset.csv` with ground-truth `binary_label` and `attack_category`) to `datasets/processed/heldout_test_replay.parquet` (or `.csv`) during preprocessing, or reconstruct deterministically with `random_state=42` so **zero training records** are ever replayed.
- **Explicit Labeling:** Banner & report header must state: *"Recorded Dataset Replay (Held-Out CICIoMT2024 Test Split) — Not Live Medical Device Monitoring."*
- **Required Capabilities:**
  - **Scenario Selector:** `Mixed Held-Out Stream`, `Normal`, `Recon`, `DoS`, `DDoS`, `MQTT`, `Spoofing`.
  - **Playback Controls:** `Start`, `Pause`, `Resume`, `Stop`, `Reset`, plus configurable replay interval (`0.2s` – `3.0s`) and batch-per-tick (`1` – `5` flows).
  - **Cached In-Memory Inference:** Cache loaded `.joblib` bundle/models via `@st.cache_resource` (reducing single-record latency from `32.74 ms` to `~1–3 ms`).
  - **Live Telemetry Table & Metrics:** Actual Label vs Predicted Label, Correct/Incorrect running counts & live accuracy, Model Confidence/Probability, Risk Score (`0–100`), Risk Tier badge, dynamic Plotly timeline/donut charts, on-demand SHAP explanation for any selected replayed flow, defensive recommendations, and downloadable CSV/PDF replay session report.
- **Memory & CPU Fit (8 GB RAM):** Replaying 1–5 rows per tick with cached models adds `< 5 MB` incremental RAM on top of the `~368 MB` baseline.

---

## 7. User Management & Role-Based Access Control (RBAC) Proposal

### 7.1 Academic & Architectural Value
Adding RBAC transforms the application from a single-user ML prototype into a realistic, multi-role **Security Operations Center (SOC) & ML Governance** system—demonstrating defense-in-depth, separation of duties, and auditability without adding clinical/patient/payment bloat.

### 7.2 Proposed SQLite Database Schema (`data/iomt_security.db`)
1. **`users`**: `id (PK)`, `username (UNIQUE)`, `full_name`, `role ('admin' | 'analyst')`, `password_hash (TEXT, Argon2id)`, `is_active (INTEGER 0/1)`, `failed_attempts (INTEGER)`, `locked_until (TEXT ISO8601)`, `created_at`, `updated_at`.
2. **`sessions`**: `session_id (PK)`, `user_id (FK -> users.id)`, `token_hash (TEXT, SHA-256)`, `expires_at (TEXT)`, `revoked (INTEGER 0/1)`, `created_at`.
3. **`audit_logs`**: `id (PK)`, `timestamp (TEXT)`, `user_id (FK, nullable)`, `username (TEXT)`, `role (TEXT)`, `action (TEXT)`, `resource (TEXT)`, `status ('SUCCESS' | 'DENIED' | 'FAILED')`, `details (TEXT)`.

### 7.3 Role Permission Matrix (Server-Side Enforced)

| Capability / View | Admin | Security Analyst | Enforcement Layer |
| :--- | :---: | :---: | :--- |
| Login / Logout / View Own Profile | Yes | Yes | `src/auth.py` |
| **User Management** (Create, Activate/Deactivate, Reset Password) | **Yes** | **No** | `require_role("admin")` in `src/user_service.py` |
| **Audit Logs** (View & Export Security Events) | **Yes** | **No** | `require_role("admin")` in `src/audit_logger.py` |
| **Dataset Management** (Upload/Activate CSV) | **Yes** | **No** | `require_role("admin")` |
| **Data Preprocessing** (Run Split/Scaler/SelectKBest) | **Yes** | **No** | `require_role("admin")` |
| **Model Training & Eval** (Retrain Models, View Metrics) | **Yes** (Train + View) | **View Only** (Eval Metrics) | `require_role("admin")` on training mutators |
| **Security Overview Dashboard** | Yes | Yes | `require_authenticated()` |
| **Threat Prediction & Risk** (CSV Upload, Single Record) | Yes | Yes | `require_authenticated()` |
| **Dataset Replay Simulation** | Yes | Yes | `require_authenticated()` |
| **Explainable AI (SHAP)** | Yes | Yes | `require_authenticated()` |
| **Security Reports** (Generate & Download CSV/PDF) | Yes | Yes | `require_authenticated()` |

### 7.4 Authentication & Security Controls
- **Password Hashing:** `argon2-cffi` (`Argon2id`, memory-hard, salted per user).
- **Session Management:** Cryptographically random `secrets.token_urlsafe(32)` stored as SHA-256 hash in `sessions` table with configurable expiration (e.g., 8 hours) and explicit logout revocation.
- **Brute-Force Protection:** Track `failed_attempts` per username; lock account for 15 minutes after 5 consecutive failures and log `DENIED` to `audit_logs`.
- **Initial Admin Bootstrap:** Never hardcode default passwords in source code. On first run (when `users` table is empty), read `IOMT_ADMIN_USER` / `IOMT_ADMIN_PASSWORD` from environment variables or present a one-time **"Initial Admin Setup"** screen in Streamlit.
- **Server-Side Authorization:** Every protected service function (`create_user`, `reset_password`, `preprocess_dataset`, `train_all_models`, `export_audit_logs`) validates the active `session_token` and `role` server-side—never relying solely on hiding sidebar navigation items.

### 7.5 Proposed Screen Structure
- **Unauthenticated:** Clean Login Card (or First-Run Initial Admin Setup if 0 users exist).
- **Authenticated:** Sidebar displays logged-in `username`, `role` badge, `Logout` button, and role-filtered navigation:
  - Shared: `Security Overview`, `Dataset Replay Simulation` (New), `Threat Prediction & Risk`, `Model Evaluation` (view-only for Analyst), `Explainable AI (SHAP)`, `Security Reports`.
  - Admin-only: `Dataset Management`, `Data Preprocessing`, `Model Training & Eval` (training controls), `User Management & Audit Logs` (New).

---

## 8. Prioritized Implementation Roadmap & Estimated Effort

| Priority | Item | Description | Est. Effort |
| :--- | :--- | :--- | :--- |
| **P0** | **Model & Bundle Caching in `src/prediction.py`** | Cache `load_preprocessing_bundle` & `load_trained_model` in memory (`@st.cache_resource` / predictor cache) to cut single-record latency from `32.74 ms` to `~1–3 ms` and enable smooth replay. | **2–3 hours** |
| **P1** | **Recorded Dataset Replay Simulation (`views/dataset_replay.py`)** | Held-out `CICIoMT2024` replay engine with Start/Pause/Resume/Stop/Reset, scenario filter (`Normal`, `Recon`, `DoS`, `DDoS`, `MQTT`, `Spoofing`), actual vs predicted metrics, live charts, SHAP, controls, and CSV/PDF export. | **6–8 hours** |
| **P2** | **User Management, SQLite Auth & Server-Side RBAC** | `src/database.py`, `src/auth.py`, `src/audit_logger.py`, `views/user_management.py`, `argon2-cffi` hashing, session TTL, 5-attempt lockout, first-run Admin setup, and server-side `require_role()` guards + unit tests. | **8–12 hours** |
| **P3** | **Concept Drift Indicator (Optional)** | Lightweight rolling prediction-confidence / feature-norm drift indicator during Dataset Replay (inspired by Repo 3's drift-awareness concept, without heavy PyTorch LSTM). | **3–4 hours** |
| **Not Required** | **Live Tshark/Scapy Sniffer, Synthetic Traffic Generator, PyTorch LSTM, Patient/Doctor/Payment Modules** | Unsuitable for hardware-free Mac demo (Tshark/Scapy require root/interfaces & lack IoMT hardware; synthetic generators produce invalid feature distributions as proven in Repo 2; clinical/payment modules are out of scope). | **0 hours (Excluded)** |

---

## 9. Technical Risks & Blockers

1. **Streamlit Rerun Model for Replay:** Streamlit's `time.sleep` + `st.rerun()` loop must cleanly handle user clicks (`Pause`, `Stop`, `Reset`) via `st.session_state` flags without blocking the UI thread. Using `st.fragment(run_every=...)` (supported in Streamlit `>=1.39.0`, already in `requirements.txt`) is cleaner and avoids full-page flicker.
2. **8 GB RAM Budget:** Adding `argon2-cffi` (`~5 MB`) and SQLite (`stdlib`) has negligible memory impact. Caching one active binary + one multiclass model keeps peak RSS well under `500 MB`.
3. **Unverified External Claims:** Repo 3's reported `98.93%` multiclass accuracy and `12.97 ms` latency could not be independently executed locally because the ~7 GB Kaggle dataset and trained weights are not included in the repository.

---

## 10. Final Recommendation

1. **Do NOT adopt code** from Repo 1 (synthetic `FeatureBuilder`, missing `xgboost` dependency, Windows-only `tshark`) or Repo 2 (no `LICENSE`, CICIDS2017 enterprise schema, broken `SyntheticTrafficSimulator`).
2. **Approve P0 + P1 first** (in-memory prediction caching + Recorded Dataset Replay Simulation on genuine held-out `CICIoMT2024` records) to immediately elevate the hardware-free academic demonstration.
3. **Approve P2 next** (SQLite + Argon2id User Management, server-side RBAC for `Admin` and `Security Analyst`, and Security Audit Logs) to complete the cybersecurity governance story.

---

## 11. Extended Reference Platform Analysis (Phase 2 Extension)

| Reference | License | Architecture & Highlights | Adopted / Adapted | Rejected & Why |
| :--- | :--- | :--- | :--- | :--- |
| **`Tahha2003/IoT-Security-Monitoring-Threat-Detection-Platform-Dashboard`** | MIT | React SPA + `demo-server.js` single-port server + WebSocket stream | Single-port FastAPI + React SPA serving, live streaming alert feed, IoT protocol/device labels | Rejected `demo-server.js` random mock alert generator (`randItem`, `randFloat`) — replaced with genuine `CICIoMT2024` ML inference |
| **`wazuh/wazuh`** | GPLv2 (`NOASSERTION`) | Enterprise XDR/SIEM with C/C++ agents & OpenSearch | Conceptual alert-to-incident lifecycle (`Detected -> Acknowledged -> Investigating -> Resolved`), audit trail | Rejected C/C++ agents, OpenSearch cluster, and GPLv2 code (too heavy for 8 GB RAM hardware-free scope) |
| **`SiteQ8/secopsdash`** | MIT | React + TypeScript + Tailwind + Lucide SOC dashboard | SOC command-center visual hierarchy, severity triage & responsive card density | Rejected static frontend-only demo data; wired to real FastAPI + SQLite + XGBoost/SHAP |
| **`Sevdeilge/ML-Based-Real-Time-IoMT-IDS`** | MIT | FastAPI + Streamlit + Windows `tshark.exe` + 21-feature XGBoost | Confirmed IoMT attack taxonomy (`MQTT`, `Spoofing`, `DoS`, `DDoS`, `Recon`) | Rejected synthetic modulo `FeatureBuilder` and Windows-only `tshark.exe` |
