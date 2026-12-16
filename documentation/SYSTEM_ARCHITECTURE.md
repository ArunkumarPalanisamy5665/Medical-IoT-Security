# System Architecture — Medical IoT Security Assessment Framework

## 1. Architectural Principles

- **Separation of Concerns:** UI (`app.py`, `pages/`, `components/`) is strictly decoupled from ML and domain logic (`src/`). Every `src/` module is independently importable and unit-testable via `pytest`.
- **Reproducibility:** Fixed random seeds (`RANDOM_STATE = 42`), versioned `.joblib` pipelines, and JSON-serialized evaluation metadata ensure every dashboard metric traces directly to actual computed results.
- **Laptop-Friendly Performance:** Designed for 8 GB RAM systems using chunked profiling, `float32` feature matrices, bounded SHAP background samples (e.g., 100–200 representative rows), and `@st.cache_resource` / `@st.cache_data` in Streamlit.

## 2. High-Level System Architecture

```mermaid
flowchart LR
    A["IoMT CSV Dataset<br/>(CICIoMT2024 / WUSTL-EHMS-2020)"] --> B["Data Loader & Validator<br/>(src/data_loader.py)"]
    B --> C["Leakage-Free Preprocessing<br/>& Feature Selection<br/>(src/preprocessing.py)"]
    C --> D["Model Training & Calibration<br/>(DT, RF, XGBoost, LR)<br/>(src/model_training.py)"]
    D --> E["Independent Evaluation<br/>(Macro-F1, FPR, FNR, AUC)<br/>(src/model_evaluation.py)"]
    D --> F["Model Registry<br/>(models/*.joblib)"]
    F --> G["Threat Prediction Engine<br/>(Single & Batch CSV)<br/>(src/prediction.py)"]
    G --> H["Cybersecurity Risk Engine<br/>(0-100 Score & Tier)<br/>(src/risk_assessment.py)"]
    F --> I["Explainable AI (SHAP)<br/>(Global & Local)<br/>(src/explainable_ai.py)"]
    E --> J["Streamlit Dark NIDS UI<br/>(app.py + pages/)"]
    H --> J
    I --> J
    J --> K["Report Generator<br/>(CSV & PDF Export)<br/>(src/report_generator.py)"]
```

## 3. Data Flow Pipeline (Level 1 DFD)

1. **Ingestion:** User selects a built-in dataset or uploads a CSV. `data_loader.py` inspects file size, validates required columns, detects infinite/missing values, and profiles class balance.
2. **Preprocessing:** `preprocessing.py` cleans `±inf` to `NaN`, removes exact duplicates (optionally configurable), splits data into Train / Validation / Test, fits imputation + scaling + encoding on Train only, and applies `feature_selection.py`.
3. **Training & Selection:** `model_training.py` trains Decision Tree, Random Forest, XGBoost, and Logistic Regression on Train, measures wall-clock training time, calibrates probabilities where enabled, and ranks models by Validation **Macro F1-score**.
4. **Evaluation:** `model_evaluation.py` evaluates all trained models on the held-out Test set, computing Accuracy, Precision, Recall, F1 (Macro & Weighted), FPR, FNR, ROC-AUC, Confusion Matrix, and Prediction Latency.
5. **Inference, Risk & XAI:** `prediction.py` validates unseen records against the saved schema, runs the persisted pipeline + best model, passes `(predicted_class, calibrated_confidence, flow_context)` to `risk_assessment.py` for 0–100 scoring, and invokes `explainable_ai.py` for SHAP feature attributions.
6. **Reporting:** `report_generator.py` compiles dataset summary, model comparison metrics, risk distribution, SHAP top features, and defensive recommendations into downloadable CSV and PDF reports.

## 4. UI/UX Architecture (Dark NIDS Design System)

Inspired by modern enterprise Network Intrusion Detection Systems (NIDS):
- **Color Palette:**
  - Canvas Background: `#0B1120` (Deep Navy)
  - Card / Panel Surface: `#111827` with `1px solid #1F2937` border
  - Primary Accent: `#3B82F6` / `#06B6D4` (Electric Blue / Cyan)
  - Semantic Status: Normal `#10B981` (Emerald Green), Medium Risk `#F59E0B` (Amber), High Risk `#F97316` (Orange), Critical Risk `#EF4444` (Red)
- **Navigation Shell:** Fixed left sidebar with brand header, role-filtered navigation across 9 views (Security Overview, Dataset Replay, Dataset Management, Data Preprocessing, Model Training & Eval, Threat Prediction & Risk, Explainable AI, Security Reports, User Management & Audit), user badge + Sign Out, and live System/Model Status indicator at the bottom.

---

## 5. Authentication, RBAC & SQLite Database Schema (`P2`)

### 5.1 Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : owns
    USERS ||--o{ AUDIT_LOGS : triggers

    USERS {
        int id PK
        text username UK
        text full_name
        text role "admin | analyst"
        text password_hash "Argon2id"
        int is_active "0 | 1"
        int failed_attempts
        text locked_until
        text created_at
        text updated_at
    }

    SESSIONS {
        int session_id PK
        int user_id FK
        text token_hash UK "SHA-256"
        text expires_at
        int revoked "0 | 1"
        text created_at
    }

    AUDIT_LOGS {
        int id PK
        text timestamp
        int user_id FK
        text username
        text role
        text action
        text resource
        text status "SUCCESS | DENIED | FAILED"
        text details
    }
```

### 5.2 Role Permission Matrix (Server-Side Enforced via `src/auth_service.py:authorize`)

| Permission / View | Admin | Security Analyst |
| :--- | :---: | :---: |
| `view_dashboard` (Security Overview) | Yes | Yes |
| `run_replay` (Recorded Dataset Replay Simulation) | Yes | Yes |
| `view_model_eval` (Model Evaluation Metrics & Charts) | Yes | Yes (Read-Only) |
| `run_prediction` (Batch & Single-Record Prediction + Risk) | Yes | Yes |
| `view_xai` (Explainable AI / SHAP) | Yes | Yes |
| `export_reports` (CSV & PDF Security Reports) | Yes | Yes |
| `manage_datasets` (Dataset Management & Upload) | Yes | No |
| `run_preprocessing` (Data Preprocessing Studio) | Yes | No |
| `train_models` (Train / Retrain ML Models) | Yes | No |
| `manage_users` (Create, Edit, Activate/Deactivate, Reset Password) | Yes | No |
| `view_audit_logs` (Inspect & Export Security Audit Logs) | Yes | No |

---

## 6. Recorded Dataset Replay & Caching Architecture (`P0` & `P1`)

- **Thread-Safe In-Memory Caching (`src/prediction.py`):** `get_cached_bundle()`, `get_cached_eval_summary()`, and `get_cached_model()` cache `.joblib` artifacts keyed by resolved path and `mtime_ns` under `threading.RLock()`. Retraining (`train_and_evaluate_all`) and re-preprocessing (`save_preprocessing_bundle`) call `clear_inference_cache()` automatically.
- **Recorded Dataset Replay (`src/replay_engine.py`, `views/dataset_replay.py`):** Reconstructs the 15% held-out `CICIoMT2024` test split (`5,327` unseen flows), strips ground-truth labels prior to calling `predict_records(..., use_cache=True)`, and streams predictions via SSE (`/api/replay/stream`) with `Event_ID` deduplication.

---

## 7. Alerts, Incident Lifecycle & Use Case Diagram

```mermaid
flowchart TD
    U1["Admin"] --> UC1["Manage Users, Datasets, Models & Plans"]
    U2["Security Analyst"] --> UC2["Academic Mode & Virtual Hospital Demo"]
    U2 --> UC3["SSE Replay & Threat Hunt"]
    U1 --> UC3
    UC3 -->|Malicious Flow| AL["Persistent SQLite Alert"]
    AL --> INC["Create Incident (Detected)"]
    INC --> ACK["Acknowledged"]
    ACK --> INV["Investigating (Notes + SHAP)"]
    INV --> RES["Resolved (Administrative Status)"]
```
