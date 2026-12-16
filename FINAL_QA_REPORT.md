# Final QA Report — Medical IoT Security Assessment Framework

**Tested Public URL:** `https://plates-improve-juan-hash.trycloudflare.com`  
**Local Origin:** `http://localhost:8501`  
**QA Browser:** Playwright Chromium (`160.0.8195.19`)  
**QA Date:** 2026-12-16

---

## 1. Infrastructure & Connectivity Verification

| Check | Result | Evidence |
| :--- | :---: | :--- |
| **Streamlit Server (`task-290`)** | **PASS** | Running on `:::8501` (`Uvicorn`) |
| **Cloudflare Tunnel (`task-239`)** | **PASS** | Connected via `quic` (`bom03`) to `http://localhost:8501` |
| **Public URL HTTP Status** | **PASS** | `HTTP 200` |
| **Streamlit WebSocket** | **PASS** | `wss://plates-improve-juan-hash.trycloudflare.com/_stcore/stream` |
| **Browser Console Errors** | **PASS** | `0` console errors |
| **Uncaught Page Errors** | **PASS** | `0` page errors |
| **Failed Network Requests** | **PASS** | `0` failed requests |

---

## 2. Live Browser Module & Page Verification (All 7 Pages / 9 Modules)

| Page / Module(s) | Interactive Checks | Layout / Visual Check | Screenshot |
| :--- | :--- | :--- | :--- |
| **1. Security Overview** (Module 1) | `35,530` records, `XGBoost` (`0.9879` Macro-F1), risk breakdown, model bars | Zero horizontal overflow (`false`) | [01_security_overview.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/01_security_overview.png) |
| **2. Dataset Management** (Module 2) | Loaded rows (`35,530`), `79` features, tabs verified | Clean dark-mode cards | [02_dataset_management.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/02_dataset_management.png) |
| **3. Data Preprocessing** (Module 3) | Leakage-free `70/15/15` controls & `Run Leakage-Free Preprocessing Pipeline` button verified | Clean layout | [03_data_preprocessing.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/03_data_preprocessing.png) |
| **4. Model Training & Eval** (Modules 4 & 5) | Binary & Multiclass tables, `XGBoost` selected, `4` Plotly charts rendered | Clean layout | [04_model_training_eval.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/04_model_training_eval.png) |
| **5. Threat Prediction & Risk** (Modules 6 & 7) | Batch `200`-row demo (`108 Malicious, 92 Normal`) + Single-record form (`Risk Score` rendered) | Clean layout | [05_threat_prediction_risk.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/05_threat_prediction_risk.png) |
| **6. Explainable AI (SHAP)** (Module 8) | Global Feature Importance + interactive `Explain Selected Record` narrative & `2` Plotly charts | Clean layout | [06_explainable_ai_shap.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/06_explainable_ai_shap.png) |
| **7. Security Reports** (Module 9) | Generated CSV & PDF reports; `2` download buttons rendered (`Download CSV Report`, `Download PDF Report`) | Clean layout | [07_security_reports.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/07_security_reports.png) |
| **8. Mobile Responsive (`390x844`)** | Sidebar auto-collapsed; KPI cards stacked vertically | Zero horizontal overflow (`false`) | [08_mobile_responsive.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/08_mobile_responsive.png) |

---

## 3. Bugs Discovered & Fixed During Browser QA

1. **Feature Shape Mismatch (`expected: 40, got 35`) on Batch Prediction:**
   - *Cause:* `models/preprocessor.joblib` had been overwritten with `35` features while saved XGBoost models expected `40`.
   - *Fix:* Aligned `views/preprocessing_studio.py` default to `40` and re-ran `scripts/train_pipeline.py` so `preprocessor.joblib` and all `.joblib` models match (`40` features). Re-tested batch & single-record prediction in Chromium — **PASS**.
2. **Empty Card Boxes Above Charts:**
   - *Cause:* Raw `<div class="nids-card">` markdown tags did not wrap subsequent `st.plotly_chart` / `st.dataframe` widgets in Streamlit.
   - *Fix:* Replaced with `st.container(border=True)` styled via `[data-testid="stVerticalBlockBorderWrapper"]` in [components/theme.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/components/theme.py).

---

## 4. Remaining Observations & Overall Status

- **Observation:** Over the Cloudflare quick tunnel, initial Plotly JS bundle hydration on the very first page load (`01_security_overview.png`) can briefly show Streamlit's skeleton placeholder before the SVG chart finishes drawing; subsequent pages (`04_model_training_eval.png`, `06_explainable_ai_shap.png`) render Plotly SVGs immediately once cached.
- **Automated Test Suite (`pytest -v`):** **`18 passed, 0 failed`** (`10.00s`, including FastAPI integration, HttpOnly cookie + CSRF, RBAC `403`, atomic quota enforcement & idempotency, CSV formula-injection sanitization, P0 caching, P1 replay, and P2 auth/lockout).
- **React + FastAPI SaaS Playwright E2E QA (`http://127.0.0.1:8000`, `0` console/page errors):**
  - Public Landing (`01_landing_dark.png`) & Simulated Pricing (`02_pricing_dark.png`) verified.
  - First-Run Admin Setup (`03_login_setup.png`), Security Overview Dark (`04_overview_dark.png`) & Light (`12_overview_light.png`), SSE Recorded Dataset Replay + SHAP (`05_replay_sse_dark.png`), Held-Out 200-Flow Prediction (`06_predict_dark.png`), Models & Eval (`07_models_dark.png`), Global & Local SHAP (`08_xai_dark.png`), PDF Download (`09_reports_dark.png`), Users & Audit (`10_users_audit_dark.png`), Settings Light (`11_settings_light.png`), SPA Refresh persistence, Analyst RBAC isolation, Tablet (`13_tablet_responsive.png`, `768x1024`, `horizontal_overflow: false`), and Mobile (`14_mobile_responsive.png`, `390x844`, `horizontal_overflow: false`) all **PASS**.
- **Streamlit Fallback (`app.py`, `:8501`):** Preserved and verified (`15 passed` prior to React migration; `./start.sh --streamlit`).
- **Overall Project Completion Status:** **COMPLETE & VERIFIED** (React + FastAPI SaaS + Streamlit Fallback).
