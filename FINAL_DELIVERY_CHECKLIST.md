# Final Delivery Checklist — Medical IoT Security Assessment Framework

**Project Title:** Medical IoT Security Assessment: An Intelligent Framework for Evaluating Cybersecurity Risks in Connected Healthcare Devices  
**Audit Date:** 2026-12-16  
**Runtime Environment:** macOS 26.6, Python 3.12.16 (`.venv`), 8 GB RAM (`libomp` installed for XGBoost)

---

## 1. Verified Features & Functional Modules (9/9 Implemented)

| Module | Implementation File(s) | Verification Status |
| :--- | :--- | :--- |
| **1. Security Overview Dashboard** | [pages/overview_dashboard.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/pages/overview_dashboard.py) | Verified via `AppTest` & HTTP 200 |
| **2. Dataset Management & EDA** | [pages/dataset_management.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/pages/dataset_management.py), [src/data_loader.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/data_loader.py) | Verified via `pytest` & `AppTest` |
| **3. Data Preprocessing & Feature Selection** | [pages/preprocessing_studio.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/pages/preprocessing_studio.py), [src/preprocessing.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/preprocessing.py), [src/feature_selection.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/feature_selection.py) | Verified leakage-free (`70/15/15` split before fit) |
| **4. ML Model Training** | [pages/model_training_lab.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/pages/model_training_lab.py), [src/model_training.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/model_training.py) | Verified (LR, DT, RF, XGBoost; Binary + Multiclass) |
| **5. Model Evaluation** | [src/model_evaluation.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/model_evaluation.py) | Verified Accuracy, Macro-F1, P/R, FPR, FNR, ROC-AUC |
| **6. Threat Prediction (Single & Batch)** | [pages/threat_prediction.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/pages/threat_prediction.py), [src/prediction.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/prediction.py) | Verified via `pytest` & `AppTest` |
| **7. Intelligent Risk Assessment** | [src/risk_assessment.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/risk_assessment.py) | Verified 0–100 scoring, tiers, recommendations |
| **8. Explainable AI (SHAP)** | [pages/explainable_ai_view.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/pages/explainable_ai_view.py), [src/explainable_ai.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/explainable_ai.py) | Verified global & local SHAP narratives |
| **9. Security Reports (CSV & PDF)** | [pages/security_reports.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/pages/security_reports.py), [src/report_generator.py](file:///Users/dreamstechnologies/StudioProjects/MLProject/src/report_generator.py) | Verified CSV & PDF export |

---

## 2. Dataset Reconciliation & Audit Findings

- **Source & Provenance:** Real multi-protocol **CICIoMT2024** flow subset streamed from HuggingFace mirror `somnath0100/CICIoMT2024Small` (derived from UNB CICIoMT2024 `CSVS/*_train.pcap_Flow.csv`). Note: The HuggingFace mirror itself has `CardData: None` (no explicit HF license metadata tag); original CICIoMT2024 terms apply via `https://www.unb.ca/cic/datasets/iomt-dataset-2024.html`.
- **Exact Record Counts:**
  - Raw rows loaded: **`35,530`** (`Normal`: `15,000`, `Recon`: `8,000`, `DoS`: `4,815`, `DDoS`: `4,332`, `MQTT`: `1,996`, `Spoofing`: `1,387`)
  - Exact duplicates removed: **`17`**
  - Net rows after deduplication: **`35,513`**
  - Stratified Splits (`70/15/15`): **`24,859`** Train + **`5,327`** Validation + **`5,327`** Test = **`35,513`**
- **Leakage & Split Limitations:**
  - Testbed identifiers (`Flow ID`, `Src IP`, `Dst IP`, `Timestamp`) are dropped before preprocessing.
  - Because flows were streamed from scenario `_train.pcap_Flow.csv` files and split via stratified random splitting, temporally adjacent flows from the same capture session can appear in both Train and Test splits (unlike an official session-disjoint test capture).
  - Numeric ports (`Src Port`, `Dst Port`) remain in the 40 selected features (`Dst Port` is a top SHAP driver), which reflects service-port signatures in the testbed.

---

## 3. Actual Test & Verification Results

- **Pytest Suite (`.venv/bin/pytest -v`):** **`8 passed, 0 failed`** in `5.68s`.
- **Streamlit `AppTest` End-to-End Verification:** All 7 pages rendered with zero exceptions and zero `use_container_width` deprecation warnings; interactive batch prediction (`200` rows), single-record prediction, local SHAP explanation, and CSV/PDF report generation all passed.
- **Cold Restart & Saved-Model Startup:** Stopped and restarted Streamlit daemon on `http://localhost:8501`; verified saved models load directly without retraining (`HTTP/1.1 200 OK`).

---

## 4. Remaining / Pending Items

- **Automated Browser Screenshots:** `chrome_devtools` MCP server was not available in this session. Use [documentation/SCREENSHOT_CHECKLIST.md](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/SCREENSHOT_CHECKLIST.md) to capture screenshots manually at `http://localhost:8501`.

---

## 5. Exact Delivery File Paths

- **Application Entrypoint:** `app.py`
- **Startup Scripts:** `start.sh` (macOS/Linux), `start.bat` (Windows)
- **Academic Reports:** `documentation/ACADEMIC_PROJECT_REPORT.docx`, `documentation/ACADEMIC_PROJECT_REPORT.pdf`, `documentation/ACADEMIC_REPORT.md`
- **Presentation Slides:** `documentation/FINAL_PRESENTATION.pptx`, `documentation/PRESENTATION_OUTLINE.md`
- **Guides & Viva:** `documentation/USER_MANUAL.md`, `documentation/INSTALLATION_GUIDE.md`, `documentation/VIVA_QA.md`, `documentation/SCREENSHOT_CHECKLIST.md`
- **Clean Delivery Archive:** `Medical_IoT_Security_Assessment_Delivery.zip`
