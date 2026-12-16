# User Manual — Medical IoT Security Assessment Framework

## 1. Starting the Application

- **macOS / Linux:** Run `./start.sh` in the project root.
- **Windows:** Double-click or run `start.bat` in the project root.
- Open your browser to `http://localhost:8501`.

## 2. Navigating the 7 Dashboard Views (9 Functional Modules)

1. **Security Overview (Module 1):** Displays real-time KPI cards (Total Analysed Records, Normal Traffic, Malicious Traffic, Attack Categories, Best Detector), Traffic Overview segment trend, Traffic & Attack Categories donut chart, Cybersecurity Risk Breakdown table, and Model Performance Summary.
2. **Dataset Management (Module 2):** Select a dataset from `datasets/raw/` or upload a new IoMT CSV file. Inspect schema type, missing/infinite values, duplicates, class imbalance, and data preview.
3. **Data Preprocessing (Module 3):** Configure duplicate removal and feature-selection cap, then run the leakage-free `Train/Val/Test` (`70/15/15`) pipeline fitted strictly on the training split.
4. **Model Training & Eval (Modules 4 & 5):** Train and compare Logistic Regression, Decision Tree, Random Forest, and XGBoost for both Binary and Multiclass tasks. Inspect interactive comparison charts, Confusion Matrices, and per-class classification reports.
5. **Threat Prediction & Risk (Modules 6 & 7):**
   - *Batch CSV Prediction:* Upload an unseen flow CSV or click **Run Demo Batch** to classify flows, compute 0–100 risk scores, view risk tier distribution, and download CSV predictions.
   - *Single-Record Prediction:* Enter flow feature values to get an instant threat classification, 0–100 risk score, explanation, and defensive recommendations.
6. **Explainable AI (SHAP) (Module 8):** View global SHAP feature importance and generate per-record SHAP waterfall/bar explanations with human-readable narratives.
7. **Security Reports (Module 9):** Generate and download formatted **CSV** and **PDF** Security Assessment Reports.
8. **Recorded Dataset Replay Simulation:** Select a scenario (`Normal`, `Recon`, `DoS`, `DDoS`, `MQTT`, `Spoofing`, or `Mixed Held-Out Stream`), configure replay speed, and use `Start` / `Pause` / `Resume` / `Stop` / `Reset` to stream genuine held-out test flows with live accuracy, risk timeline, SHAP inspection, and report export.
9. **User Management & Security Audit Logs (Admin Only):** Create `Admin` or `Security Analyst` accounts, activate/deactivate users, reset passwords, and inspect/download security audit logs.

## Hardware-Free Academic Demonstration Workflow
1. **Login:** Complete First-Run Initial Admin Setup (or sign in as `Admin` / `Security Analyst`).
2. **Security Overview:** Review dataset provenance (`35,530` flows), 5 attack categories, and best model (`XGBoost`) metrics.
3. **Normal Traffic Replay:** Open **Dataset Replay**, select `Normal`, click **▶ Start**, and observe Low-risk classifications.
4. **Malicious Traffic Replay:** Switch to `DDoS` or `Mixed Held-Out Stream`, click **▶ Start**, and observe live threat detections, accuracy counters, and Risk Score spikes.
5. **Risk Assessment & SHAP Explanation:** Select any replayed step and click **Compute SHAP Explanation for Selected Step** to inspect top driving flow features and defensive recommendations.
6. **Security Report:** Download the replay CSV/PDF report or open **Security Reports** to export the full assessment.
