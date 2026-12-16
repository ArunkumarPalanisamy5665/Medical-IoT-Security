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

## Complete 19-Step College Demonstration Guide
1. Start the application (`./start.sh`) and open `http://localhost:8000`.
2. Complete First-Run Initial Admin Setup or Sign In at `/login`.
3. Switch to **Academic Mode** in the top bar (`/app/academic`).
4. Open **Virtual Hospital Network** (`/app/hospital`) to inspect the 7 illustrative virtual medical devices.
5. Return to **Academic Demo** and click **Run Recorded Normal Traffic** to verify Low-risk Normal predictions.
6. Click **Run Recorded DDoS Attack** to verify actual ML-generated malicious detections, risk scores, and severities.
7. Click **Explain Latest Replayed Flow** to review SHAP feature attributions.
8. Switch to **Enterprise Mode** → **Alerts & Incidents** (`/app/incidents`) to verify automatic SQLite alert creation.
9. Select an alert, click **Create Incident**, and transition status (`Detected → Acknowledged → Investigating → Resolved`).
10. Open **Reports** (`/app/reports`) and download the PDF Security Report.
11. Open **Settings & Plan** (`/app/settings`) to verify simulated subscription quotas and usage metering.
12. Open **Users & Audit** (`/app/users`) to verify Admin-only user management and audit logs, then **Sign Out** to verify session protection.
