# Final-Year Presentation Outline (12 Slides)

1. **Title Slide:** Medical IoT Security Assessment: An Intelligent Framework for Evaluating Cybersecurity Risks in Connected Healthcare Devices.
2. **Problem Statement & Motivation:** Growth of connected healthcare (IoMT), constraints of legacy medical devices, limitations of signature-based IDS and opaque ML classifiers.
3. **Project Objectives:** Dataset-driven detection, leakage-free preprocessing, multi-model ML benchmarking, calibrated 0–100 risk scoring, SHAP explainability, and interactive NIDS dashboard.
4. **Literature Survey & Existing Limitations:** Review of CICIoMT2024 (Dadkhah et al., 2024) and WUSTL-EHMS-2020 (Hady et al., 2020); gaps in risk quantification and explainability.
5. **Proposed System Architecture:** End-to-end modular pipeline (`data_loader` -> `preprocessing` -> `model_training` -> `risk_assessment` -> `explainable_ai` -> `Streamlit NIDS UI`).
6. **Dataset Overview & Quality Profiling:** Schema, features (network flows + patient biometrics), class imbalance, and identifier-leakage removal.
7. **Leakage-Free Preprocessing & Feature Selection:** Train/Val/Test (70/15/15) split before fitting `SimpleImputer`, `RobustScaler`, `OrdinalEncoder`, and `VarianceThreshold` + RF feature ranking.
8. **ML Models & Evaluation Methodology:** Logistic Regression, Decision Tree, Random Forest, XGBoost; model selection via Validation Macro F1-score; independent Test evaluation (FPR, FNR, ROC-AUC).
9. **Intelligent Cybersecurity Risk Assessment:** Formula combining attack severity weight (65%), calibrated confidence (25%), and flow anomaly context (10%) into Low/Medium/High/Critical tiers.
10. **Explainable AI (SHAP):** Global feature importance (`TreeExplainer`) and per-record human-readable narratives.
11. **Live Dashboard & Report Export Demo:** Walkthrough of Dark NIDS Streamlit UI and CSV/PDF Security Assessment Reports.
12. **Conclusion, Limitations & Future Enhancements:** Offline dataset scope, non-clinical risk disclaimer, future streaming/federated IoMT deployment.
