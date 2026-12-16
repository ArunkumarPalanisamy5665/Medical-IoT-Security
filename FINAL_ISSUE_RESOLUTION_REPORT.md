# Final Issue-Resolution Report — Medical IoT Security Assessment Framework

**Date:** 2026-12-16  
**Verified URL:** `http://localhost:8501` (`HTTP 200`, WebSocket `ws://localhost:8501/_stcore/stream`)  
**Automated Tests:** `pytest -v` (`8 passed, 0 failed` in `5.95s`)  
**Browser QA:** Playwright Chromium (`160.0.8195.19`) — `0` console errors, `0` page errors, `0` failed requests

---

## 1. Priority 1 — Functional & Terminology Corrections Resolved

| Issue | Resolution | Verification |
| :--- | :--- | :--- |
| **Blank chart containers on Security Overview** | Replaced raw HTML `<div class="nids-card">` wrappers with `st.container(border=True)` styled via `[data-testid="stVerticalBlockBorderWrapper"]`, and updated Playwright wait logic for `stSkeleton` detachment + `svg.main-svg`. | `plotly_svgs: 6` on [01_security_overview.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/01_security_overview.png) |
| **Truncated attack categories KPI (`[:3]`)** | Removed `[:3]` slice in [overview_dashboard.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/views/overview_dashboard.py) so all 5 malicious categories (`Recon, DoS, DDoS, MQTT, Spoofing`) display dynamically. | `has_all_5_cats: true` |
| **Misleading "real-time telemetry" & biometric wording** | Updated captions/KPIs in [overview_dashboard.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/views/overview_dashboard.py) and [explainable_ai_view.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/views/explainable_ai_view.py) to accurately state **dataset-based cybersecurity assessment** and **network traffic flow features**. | Verified in screenshots |
| **Demo prediction sample source & confidence vs probability** | Clarified button label and caption in [threat_prediction.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/views/threat_prediction.py) distinguishing the 200-flow dataset sample from external unseen CSV uploads and noting **Calibrated Model Confidence != validated attack probability**. | Verified in [05a_threat_prediction_batch.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/05a_threat_prediction_batch.png) |
| **Preprocessing before/after stats** | Enhanced [preprocessing_studio.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/views/preprocessing_studio.py) to display Raw Rows (`35,530`), Duplicates Removed (`17`), Net Clean Rows (`35,513`), Train/Val/Test (`24,859`/`5,327`/`5,327`), and Selected Features (`40 / 79`). | Verified in [03_data_preprocessing_executed.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/03_data_preprocessing_executed.png) |
| **ROC-AUC probability verification** | Confirmed `src/model_evaluation.py` computes ROC-AUC from `predict_proba` (never confusion matrices) and documented this in [model_training_lab.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/views/model_training_lab.py). | Verified in [04a_model_eval_binary.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/04a_model_eval_binary.png) & [04b_model_eval_multiclass.png](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/screenshots/04b_model_eval_multiclass.png) |

---

## 2. Priority 2 — UI/UX Improvements Resolved

- **Sidebar Navigation Icons:** Added consistent icons across all 7 navigation items in [app.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/app.py).
- **Whitespace & Typography:** Reduced top `.block-container` padding (`1.5rem`) and added tablet (`<=1024px` flex-wrap) and mobile (`<=768px`) responsive rules in [components/theme.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/components/theme.py).
- **Readable Table Headers & Best Model Highlight:** Replaced underscore column names with readable headers in [model_training_lab.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/views/model_training_lab.py) and [threat_prediction.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/views/threat_prediction.py), and added `★ Best` status highlighting.
- **Semantic Risk Colors:** Enforced consistent `Low` (Green `#10B981`), `Medium` (Amber `#F59E0B`), `High` (Orange `#F97316`), and `Critical` (Red `#EF4444`) across donut charts ([components/charts.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/components/charts.py)) and badges.
- **Chart Legend Spacing:** Adjusted `plot_traffic_overview_trend` top margin (`t=58`) so legend and title never overlap.

---

## 3. Priority 3 — Academic Accuracy & Documentation

Updated [ACADEMIC_REPORT.md](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/ACADEMIC_REPORT.md), [ACADEMIC_PROJECT_REPORT.docx](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/ACADEMIC_PROJECT_REPORT.docx), [ACADEMIC_PROJECT_REPORT.pdf](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/ACADEMIC_PROJECT_REPORT.pdf), and [FINAL_PRESENTATION.pptx](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/FINAL_PRESENTATION.pptx) to explicitly document:
- Dataset provenance (`CICIoMT2024` subset via `somnath0100/CICIoMT2024Small`), raw (`35,530`) vs processed (`35,513`) counts, and dataset class proportions (`57.8%` malicious) vs predicted threat rates.
- Limitations of stratified random splitting of sequential scenario flows and port-feature leakage.
- Non-clinical heuristic nature of the 0–100 cybersecurity risk score.

---

## 4. Priority 4 — Captured Screenshot Inventory (`documentation/screenshots/`)

- **Before (Blank Charts & Squeeze):** Previously observed in earlier QA pass (skeletons on `01_security_overview.png` and squeezed KPIs on `08_tablet_responsive.png`).
- **After (All Rendered & Responsive):**
  - `01_security_overview.png` (Desktop, both charts rendered)
  - `02_dataset_management.png`
  - `03_data_preprocessing_executed.png`
  - `04a_model_eval_binary.png` & `04b_model_eval_multiclass.png`
  - `05a_threat_prediction_batch.png` & `05b_threat_prediction_single.png`
  - `06_explainable_ai_shap.png`
  - `07_security_reports.png`
  - `08_tablet_responsive.png` (`768x1024`, `horizontal_overflow: false`)
  - `09_mobile_responsive.png` (`390x844`, `horizontal_overflow: false`)
