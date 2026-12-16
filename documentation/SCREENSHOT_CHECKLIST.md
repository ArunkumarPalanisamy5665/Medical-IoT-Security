# Manual Screenshot Checklist (Academic Documentation)

Automated browser screenshot capture was unavailable in this session because the `chrome_devtools` MCP server was not loaded. Use this checklist to capture verified screenshots at `http://localhost:8501` for your academic report:

1. **`01_security_overview.png`** — Open `Security Overview`. Capture full-width view showing 5 KPI cards (`35,530` Total Analysed Records, `15,000` Normal, `20,530` Malicious, `5` Attack Categories, `XGBoost`), Traffic Overview line chart, Traffic & Attack Categories donut, Risk Assessment table, and Model Performance bars.
2. **`02_dataset_management.png`** — Open `Dataset Management`. Capture dataset KPIs (`35,530` rows, `79` features, `17` duplicates) and the `Dataset Preview` / `Class Distribution` tabs.
3. **`03_data_preprocessing.png`** — Open `Data Preprocessing`. Capture split configuration (`70/15/15`) and leakage-free pipeline controls.
4. **`04_model_training_eval.png`** — Open `Model Training & Eval`. Capture Binary & Multiclass comparison tables, grouped bar chart, and XGBoost Confusion Matrix.
5. **`05_threat_prediction_risk.png`** — Open `Threat Prediction & Risk`. Click **Run Demo Batch on Active Dataset Sample (200 rows)** and capture the predictions table + `Predicted Risk Tier Distribution` donut.
6. **`06_single_record_risk.png`** — Switch to `Single-Record Interactive Prediction`, click **Predict & Assess Risk**, and capture the Risk Score (`0–100`), Risk Badge, explanation, and defensive recommendations.
7. **`07_explainable_ai_shap.png`** — Open `Explainable AI (SHAP)`. Capture Global Feature Importance bar chart, then click **Explain Selected Record** and capture the local SHAP narrative and bar chart.
8. **`08_security_reports.png`** — Open `Security Reports`. Click **Generate CSV Assessment Report** and **Generate PDF Security Report** and capture both download buttons.
