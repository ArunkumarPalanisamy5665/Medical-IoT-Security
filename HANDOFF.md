# HANDOFF — Medical IoT Security Assessment Framework

## Objective & Scope
Software-based, hardware-free B2B Healthcare Cybersecurity SaaS & academic framework (`CICIoMT2024` subset, `35,530` flows) with leakage-reduced ML (`LR`, `DT`, `RF`, `XGBoost`), `FrozenEstimator` calibration, `0–100` heuristic risk scoring, SHAP XAI, SSE Recorded Replay, Virtual Hospital, Alerts & Incidents, Argon2id/HttpOnly RBAC, and simulated billing. No live hardware, clinical safety claims, or real payments.

## Current State
- **Branch & Commit:** `fix/ml-correctness-audit` at `f5c56c2` (all 18 ML correctness audit items verified).
- **Verified Working:**
  - `src/data_loader.py` & `src/preprocessing.py`: `Src Port`/`Dst Port` excluded (`77` features); per-category chronological `60/10/15/15` split (`20,514 / 3,418 / 5,128 / 5,129` from `34,189` deduplicated rows); `RobustScaler + arcsinh + StandardScaler`; `train_norm_p99 = 11.868932` persisted; `models/heldout_test_manifest.csv` (`5,129` rows).
  - `src/model_training.py`: `FrozenEstimator` + `CalibratedClassifierCV(sigmoid)` on `X_cal` (all 8 models verified); `compute_sample_weight("balanced")` on multiclass XGBoost.
  - `src/prediction.py` & `src/replay_engine.py`: Single-vs-batch `Risk_Score` invariance via `train_norm_p99`; replay loads `heldout_test_manifest.csv`.
  - Misleading CSV row-order `segment_trend` chart removed from `api/routers/dashboard.py`, `frontend/src/pages/OverviewPage.tsx`, and `views/overview_dashboard.py`.
  - Academic deliverables (`ACADEMIC_PROJECT_REPORT.{docx,pdf}`, `FINAL_PRESENTATION.pptx`) and `Medical_IoT_Security_Assessment_Delivery.zip` regenerated and clean-install verified in `/tmp/mlproject_zip_full_verify` on Python 3.12.
- **Metrics (Chronological Test Split, n=5,129):** Binary RF `91.52%` acc (`0.9149` Macro-F1, `0.9903` AUC); Multiclass XGBoost `76.70%` acc (`0.5990` Macro-F1, `0.9315` AUC); Multiclass LR ROC-AUC `0.5133 -> 0.7956`.

## Files Changed (`f5c56c2`)
- Core ML & App: `src/{data_loader,preprocessing,model_training,prediction,replay_engine}.py`, `api/routers/dashboard.py`, `frontend/src/pages/OverviewPage.tsx`, `views/overview_dashboard.py`, `requirements.txt` (pinned `==`).
- Tests & Docs: `tests/test_{preprocessing,models_and_eval,prediction_and_risk}.py`, `scripts/generate_academic_deliverables.py`, `README.md`, `FINAL_QA_REPORT.md`, `documentation/*`, `Medical_IoT_Security_Assessment_Delivery.zip`.

## Decisions & Reasons
- **Per-category chronological split:** Global chronological split drops attack classes captured on earlier dates (`2023-05-09`..`2023-12-09`); per-category chronological preserves all 6 classes without temporal interleaving.
- **Python 3.12 `.venv`:** Pinned `numpy==2.0.2` / ML wheels target Python 3.12 (system Python 3.15 fails source build).

## Failed Attempts & Blockers
- System `python3` (3.15) failed compiling `numpy==2.0.2`; resolved by explicitly using `python3.12 -m venv .venv`.
- No live hospital network taps; cross-hospital generalization beyond `CICIoMT2024` remains unestablished.

## Exact Next Steps
1. Recheck `git status` and `git branch` (`fix/ml-correctness-audit`).
2. Merge `fix/ml-correctness-audit` into `development` / `main` and push if ready for release.

## Commands
```bash
./start.sh                                      # Production React + FastAPI SaaS (http://127.0.0.1:8000)
./start.sh --streamlit                          # Streamlit fallback (http://127.0.0.1:8501)
.venv/bin/pytest -v                             # 22 passed
cd frontend && npx tsc --noEmit && npm run build
.venv/bin/python scripts/qa_react_playwright.py # Playwright E2E (Desktop/Tablet/Mobile, Dark/Light)
.venv/bin/python scripts/train_pipeline.py      # Retrain ML pipeline & refresh artifacts
```
