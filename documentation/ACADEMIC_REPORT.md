# Academic Project Report — Medical IoT Security Assessment Framework

**Title:** Medical IoT Security Assessment: An Intelligent Framework for Evaluating Cybersecurity Risks in Connected Healthcare Devices

---

## 1. Abstract

Connected healthcare environments increasingly rely on Internet of Medical Things (IoMT) devices communicating over Wi-Fi, MQTT, and TCP/IP networks. These resource-constrained devices are exposed to volumetric Distributed Denial-of-Service (DDoS), Denial-of-Service (DoS), MQTT protocol abuse, Reconnaissance, and ARP Spoofing attacks. This project presents a software-based, locally executable **Medical IoT Security Assessment Framework** that combines leakage-reduced Machine Learning preprocessing, multi-model classification (Logistic Regression, Decision Tree, Random Forest, and XGBoost), `FrozenEstimator`-calibrated 0–100 cybersecurity risk scoring, and SHAP-based Explainable AI (XAI) within a React + FastAPI Security Operations platform (with Streamlit fallback). Evaluated on a 35,530-flow multi-protocol subset of the real **CICIoMT2024** benchmark dataset using a **per-category chronological 60/10/15/15 split** with `Src Port` and `Dst Port` excluded, **Random Forest** achieved **91.52% accuracy (0.9149 Macro-F1, 0.9903 ROC-AUC)** for binary threat detection and **XGBoost** achieved **76.70% accuracy (0.5990 Macro-F1, 0.9315 ROC-AUC)** across 6 traffic classes (`Normal`, `DDoS`, `DoS`, `MQTT`, `Recon`, `Spoofing`).

## 2. Introduction & Problem Statement

Healthcare IoMT devices—including patient monitors, infusion pumps, and smart medical gateways—prioritize clinical availability and low power over heavy endpoint security controls. Signature-based Intrusion Detection Systems fail to detect novel flow patterns, while standard ML classifiers suffer from three practical gaps:
1. **Data Leakage & Accuracy Paradox:** Naive evaluation on imbalanced traffic inflates accuracy while failing on minority attack classes.
2. **Lack of Risk Context:** Raw binary (`0`/`1`) labels do not quantify operational severity or guide incident response.
3. **Opaque Decisions:** Security analysts require feature-level explanations (XAI) to trust and act on automated alerts.

## 3. Dataset & Leakage-Free Preprocessing

- **Dataset Provenance:** A `35,530`-flow multi-protocol **CICIoMT2024 subset** obtained from the public HuggingFace mirror (`somnath0100/CICIoMT2024Small`), derived from the Canadian Institute for Cybersecurity (UNB) CICIoMT2024 dataset (`https://www.unb.ca/cic/datasets/iomt-dataset-2024.html`). Redistribution and usage remain subject to the original UNB CICIoMT2024 academic terms.
- **Raw vs. Processed Counts:** Raw loaded flows: `35,530`. With `Src Port` and `Dst Port` previously retained, `17` duplicates were removed (`35,513` net). After excluding `Src Port` and `Dst Port` (`77` features) and downcasting `float64 -> float32`, flows differing only in ephemeral port numbers collapsed into `1,341` exact feature-space duplicates, leaving **`34,189`** unique flows (`Normal`: `14,801`, `Recon`: `7,482`, `DoS`: `4,646`, `DDoS`: `4,325`, `MQTT`: `1,563`, `Spoofing`: `1,372`).
- **Cross-Partition Overlap:** Across the `40` selected features, only `12` unique feature vectors appear in both Train and Test (`0` between Calibration and Test). Within each category, timestamps are ordered monotonically (`Train <= Cal <= Val <= Test`), with 1-second timestamp ties noted at `DDoS` (`14:59:31`) and `DoS` (`18:26:07`, `17:19:18`) boundaries.
- **Dataset Class Proportions:** `Normal`: `15,000` (`42.2%`), `Recon`: `8,000` (`22.5%`), `DoS`: `4,815` (`13.6%`), `DDoS`: `4,332` (`12.2%`), `MQTT`: `1,996` (`5.6%`), `Spoofing`: `1,387` (`3.9%`). *(Note: These reflect the assembled dataset subset's proportions—57.8% malicious—not real-world hospital traffic prevalence or predicted threat rates.)*
- **Splitting & Preprocessing (`ColumnTransformer` fitted strictly on Train):** Per-category chronological `60% / 10% / 15% / 15%` split yielding `20,514` Train, `3,418` Calibration, `5,128` Validation, and `5,129` independent Test rows. Median imputation + `RobustScaler` + `arcsinh` + `StandardScaler` for numeric features, `OrdinalEncoder` for categoricals, followed by `VarianceThreshold`, collinearity pruning (`r > 0.98`), and Random Forest feature ranking selecting the top `40` features.

## 4. Experimental Results (Independent Chronological Test Split, n = 5,129)

### 4.1 Binary Classification (Normal vs. Malicious)

| Model | Accuracy | Macro-F1 | Macro-Precision | Macro-Recall | FPR | FNR | ROC-AUC | Train Time (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression** | 0.7953 | 0.7945 | 0.8339 | 0.8181 | 0.0122 | 0.3517 | 0.8126 | 0.072 |
| **Decision Tree** | 0.6389 | 0.6217 | 0.7575 | 0.6798 | 0.0158 | 0.6246 | 0.8762 | 0.215 |
| **Random Forest (Selected)** | **0.9152** | **0.9149** | **0.9174** | **0.9247** | **0.0045** | **0.1461** | **0.9903** | 0.522 |
| **XGBoost** | 0.8912 | 0.8911 | 0.8982 | 0.9034 | 0.0059 | 0.1873 | 0.9884 | 0.316 |

### 4.2 Multiclass Classification (6 Classes)

| Model | Accuracy | Macro-F1 | Macro-Precision | Macro-Recall | FPR | FNR | ROC-AUC | Train Time (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression** | 0.7424 | 0.5733 | 0.6525 | 0.5640 | 0.0689 | 0.4360 | 0.7956 | 0.699 |
| **Decision Tree** | 0.5258 | 0.3632 | 0.3988 | 0.4108 | 0.1291 | 0.5892 | 0.6645 | 0.170 |
| **Random Forest** | 0.5245 | 0.3975 | 0.4888 | 0.4249 | 0.1342 | 0.5751 | 0.9048 | 0.354 |
| **XGBoost (Selected)** | **0.7670** | **0.5990** | **0.6493** | **0.6536** | **0.0586** | **0.3464** | **0.9315** | 1.799 |

### 4.3 Two-Stage End-to-End Pipeline & Calibration Quality (n = 5,129)

- **Two-Stage Pipeline (Binary Random Forest -> Multiclass XGBoost on `heldout_test_manifest.csv`):** Accuracy = **`0.7639`**, Macro-F1 = **`0.5200`**, Weighted-F1 = **`0.7368`** (note: `387` malicious-predicted flows where multiclass XGBoost predicted `Normal` fell back to `"Attack"`, primarily in `DoS`).
- **Calibration (`FrozenEstimator` + Sigmoid on `X_cal`, Brier / LogLoss):** Binary Random Forest improved from `0.1295 / 0.3843` (raw) to **`0.0768 / 0.2646`** (calibrated); Binary XGBoost improved from `0.0878 / 0.2843` to **`0.0734 / 0.2398`**; Multiclass XGBoost LogLoss improved from `1.4917` to **`1.3797`** (Brier `0.3834` raw vs `0.3893` calibrated). See `documentation/screenshots_saas/reliability_{binary,multiclass}.png`.

## 5. Intelligent Cybersecurity Risk Assessment Methodology

For each predicted flow, a transparent composite score in `[0, 100]` is computed:
- **Normal Traffic:** `Risk Score = (1.0 - calibrated_confidence) * 20.0` (always `<= 20`, `Low` tier).
- **Malicious Traffic:** `Risk Score = clip(severity_weight * 65.0 + calibrated_confidence * 25.0 + flow_anomaly_context * 10.0, 0, 100)`.
- **Tiers:** `Low` (`0–24.99`), `Medium` (`25–49.99`), `High` (`50–74.99`), `Critical` (`75–100`).

## 6. Explainable AI (SHAP) Findings

Using `shap.TreeExplainer` on the selected XGBoost model across `200` test flows (`100` background samples), the top 3 global threat-driving features were:
1. `FWD Init Win Bytes` (mean `|SHAP| = 0.053717`)
2. `Subflow Fwd Bytes` (mean `|SHAP| = 0.033055`)
3. `Packet Length Mean` (mean `|SHAP| = 0.031021`)

## 7. Limitations & Future Enhancements

- **Offline Subset & Provenance:** Models are evaluated on an offline `35,530`-flow subset of CICIoMT2024 rather than live hospital network taps.
- **Temporal & Cross-Session Limitations:** Per-category chronological `60/10/15/15` splitting evaluates models on later capture windows with `Src Port` and `Dst Port` excluded; however, cross-hospital or unseen-device generalization beyond CICIoMT2024 is not yet established.
- **Proposed Heuristic Risk Framework:** The 0–100 risk score is a proposed cybersecurity impact heuristic; **model confidence is a calibrated score, not an empirically validated attack probability**, and **risk scores do not represent clinically validated patient safety ratings**.
- **Future Work:** Multi-site hospital captures, streaming packet-to-flow ingestion, and federated learning across healthcare sites.

---

## 8. Inference Optimization, Recorded Replay & RBAC Enhancements (`P0`–`P2`)

- **P0 — In-Memory Inference Caching & Anomaly Baseline:** Thread-safe caching (`src/prediction.py`) with `mtime_ns` staleness checks and training-derived `train_norm_p99` (`11.868932`) guarantees identical `Risk_Score` for single-record and batch inference.
- **P1 — Recorded Dataset Replay Simulation:** `src/replay_engine.py` streams the persisted `models/heldout_test_manifest.csv` (`5,129` held-out CICIoMT2024 test records) across `Normal`, `Recon`, `DoS`, `DDoS`, `MQTT`, `Spoofing`, and `Mixed Held-Out Stream` scenarios with `Start`/`Pause`/`Resume`/`Stop`/`Reset` controls, live accuracy, SHAP, defensive recommendations, and CSV/PDF export.
- **P2 — Authentication, User Management & RBAC:** `src/auth_db.py`, `src/auth_service.py`, `api/deps.py`, and `api/routers/` implement SQLite persistence (`users`, `sessions`, `audit_logs`, `alerts`, `incidents`), Argon2id hashing, HttpOnly cookie + CSRF protection, 5-attempt lockout, 8-hour session TTL, last-active-Admin protection, and server-side `Admin` vs `Security Analyst` authorization.
- **Verification:** `22/22` `pytest` tests and full Playwright Chromium QA (`Desktop`, `Tablet`, `Mobile`, `0` page errors) passed. See [REFERENCE_PROJECT_ANALYSIS.md](documentation/REFERENCE_PROJECT_ANALYSIS.md) and [FINAL_QA_REPORT.md](FINAL_QA_REPORT.md).
