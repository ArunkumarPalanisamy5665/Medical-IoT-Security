# Implementation Plan — Medical IoT Security Assessment Framework

## 1. Execution Phases

| Phase | Scope | Key Deliverables | Verification Gate |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Project Analysis & Architecture | `PROJECT_ANALYSIS.md`, `IMPLEMENTATION_PLAN.md`, `SYSTEM_ARCHITECTURE.md`, `DATASET_ANALYSIS.md`, `RESEARCH_REFERENCES.md` | All 5 docs reviewed and aligned |
| **Phase 2** | Environment & Project Scaffolding | Python 3.12 `.venv`, `requirements.txt`, `.gitignore`, modular directory structure, `config/settings.py` | `python -c "import sklearn, xgboost, shap, streamlit, plotly"` passes |
| **Phase 3** | Dataset Acquisition & Preprocessing | Automated dataset downloader/verifier, `src/data_loader.py`, `src/preprocessing.py`, `src/feature_selection.py` | Real dataset loaded, validated, split without leakage |
| **Phase 4** | ML Model Training & Evaluation | `src/model_training.py`, `src/model_evaluation.py`, saved `.joblib` models + evaluation JSON/CSV | All 4 models trained (Binary + Multiclass), actual metrics recorded |
| **Phase 5** | Threat Prediction & Risk Assessment | `src/prediction.py`, `src/risk_assessment.py` | Single & batch CSV prediction + 0–100 risk score verified |
| **Phase 6** | Explainable AI (XAI) | `src/explainable_ai.py` | SHAP global importance & per-record explanations verified |
| **Phase 7** | Dark NIDS Streamlit Dashboard | `app.py`, `components/`, `pages/` matching dark NIDS UI design | All 9 modules interactive, zero hardcoded metrics |
| **Phase 8** | Report Generation & Export | `src/report_generator.py` (CSV + PDF export) | Validated downloadable CSV & PDF reports |
| **Phase 9** | End-to-End Testing & Optimization | `tests/` Pytest suite covering all modules & edge cases | `pytest` passes 100% |
| **Phase 10** | Final Academic Documentation | `README.md`, `documentation/ACADEMIC_REPORT.md`, `PRESENTATION_OUTLINE.md`, `VIVA_QA.md` | Docs match actual code, metrics, and test output |

## 2. Directory Structure

```text
MLProject/
├── app.py                          # Main Streamlit entrypoint & navigation shell
├── requirements.txt                # Pinned Python dependencies
├── README.md                       # Setup, dataset download, and run instructions
├── .gitignore                      # Exclude .venv, large raw CSVs, caches, temp reports
├── config/
│   ├── __init__.py
│   └── settings.py                 # Centralized paths, design tokens, risk weights, model defaults
├── datasets/
│   ├── raw/                        # Original downloaded dataset CSVs
│   └── processed/                  # Cleaned, split, and schema-normalized artifacts
├── src/
│   ├── __init__.py
│   ├── data_loader.py              # Dataset discovery, chunked loading, schema & quality profiling
│   ├── preprocessing.py            # Leakage-free sklearn ColumnTransformer & split pipeline
│   ├── feature_selection.py        # Variance, correlation, and mutual-information/tree selection
│   ├── model_training.py           # DT, RF, XGBoost, LR training + calibration + Joblib persistence
│   ├── model_evaluation.py         # Accuracy, P/R/F1, Macro-F1, FPR, FNR, ROC-AUC, confusion matrix
│   ├── prediction.py               # Single-record & batch CSV inference with schema validation
│   ├── risk_assessment.py          # Transparent 0-100 risk scoring & defensive recommendations
│   ├── explainable_ai.py           # Optimized SHAP TreeExplainer / LinearExplainer wrapper
│   └── report_generator.py         # Executive CSV and formatted PDF report generator
├── components/
│   ├── __init__.py
│   ├── theme.py                    # Dark NIDS CSS tokens, sidebar, KPI cards, badges
│   └── charts.py                   # Reusable Plotly dark-mode charts (line, donut, bar, SHAP, CM)
├── pages/
│   ├── __init__.py
│   ├── overview_dashboard.py       # Module 1: Security Overview Dashboard
│   ├── dataset_management.py       # Module 2: Dataset Management & EDA
│   ├── preprocessing_studio.py     # Module 3: Data Preprocessing & Feature Selection
│   ├── model_training_lab.py       # Module 4 & 5: Model Training & Evaluation Comparison
│   ├── threat_prediction.py        # Module 6 & 7: Threat Prediction & Risk Assessment
│   ├── explainable_ai_view.py      # Module 8: Global & Local SHAP Explanations
│   └── security_reports.py         # Module 9: Downloadable CSV & PDF Security Reports
├── models/                         # Saved .joblib models, encoders, preprocessors, metrics.json
├── reports/                        # Generated CSV and PDF assessment reports
├── scripts/
│   ├── download_dataset.py         # Reproducible dataset fetcher with fallback & instructions
│   └── train_pipeline.py           # CLI runner to execute end-to-end training & evaluation
├── tests/
│   ├── conftest.py
│   ├── test_data_loader.py
│   ├── test_preprocessing.py
│   ├── test_models_and_eval.py
│   ├── test_prediction_and_risk.py
│   ├── test_explainable_ai.py
│   └── test_report_generator.py
└── documentation/
    ├── PROJECT_ANALYSIS.md
    ├── IMPLEMENTATION_PLAN.md
    ├── SYSTEM_ARCHITECTURE.md
    ├── DATASET_ANALYSIS.md
    ├── RESEARCH_REFERENCES.md
    ├── ACADEMIC_REPORT.md
    ├── PRESENTATION_OUTLINE.md
    └── VIVA_QA.md
```

## 3. Data Leakage Prevention Strategy

1. **Split Before Transform:** Dataset is split into `train` (70%), `validation` (15%), and `test` (15%) using stratified splitting (or session/file-based splitting when official train/test CSVs exist, as in `CICIoMT2024`).
2. **Fit Only on Train:** Imputers (`SimpleImputer`), scalers (`RobustScaler`/`StandardScaler`), encoders (`OrdinalEncoder`/`OneHotEncoder`), and feature selectors are fitted **exclusively** on `X_train` and applied via `.transform()` to `X_val` and `X_test`.
3. **Class Imbalance Handling:** Class weights (`class_weight='balanced'` / `scale_pos_weight`) or training-only resampling are applied strictly inside the training fold—never on validation or test sets.
4. **Independent Test Set:** Model selection and hyperparameter choices use validation Macro F1-score; `X_test` is evaluated once after model selection.
