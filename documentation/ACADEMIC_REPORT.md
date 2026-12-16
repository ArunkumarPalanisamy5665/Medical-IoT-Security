# Academic Project Report — Medical IoT Security Assessment Framework

**Title:** Medical IoT Security Assessment: An Intelligent Framework for Evaluating Cybersecurity Risks in Connected Healthcare Devices

---

## 1. Abstract

Connected healthcare environments increasingly rely on Internet of Medical Things (IoMT) devices communicating over Wi-Fi, MQTT, and TCP/IP networks. These resource-constrained devices are exposed to volumetric Distributed Denial-of-Service (DDoS), Denial-of-Service (DoS), MQTT protocol abuse, Reconnaissance, and ARP Spoofing attacks. This project presents a software-based, locally executable **Medical IoT Security Assessment Framework** that combines leakage-free Machine Learning preprocessing, multi-model classification (Logistic Regression, Decision Tree, Random Forest, and XGBoost), calibrated 0–100 cybersecurity risk scoring, and SHAP-based Explainable AI (XAI) within an interactive dark-mode Network Intrusion Detection System (NIDS) dashboard. Evaluated on a 35,530-flow multi-protocol subset of the real **CICIoMT2024** benchmark dataset, **XGBoost** achieved **98.82% accuracy (0.9879 Macro-F1, 0.9992 ROC-AUC)** for binary threat detection and **96.64% accuracy (0.9357 Macro-F1, 0.9977 ROC-AUC)** across 6 traffic classes (`Normal`, `DDoS`, `DoS`, `MQTT`, `Recon`, `Spoofing`).

## 2. Introduction & Problem Statement

Healthcare IoMT devices—including patient monitors, infusion pumps, and smart medical gateways—prioritize clinical availability and low power over heavy endpoint security controls. Signature-based Intrusion Detection Systems fail to detect novel flow patterns, while standard ML classifiers suffer from three practical gaps:
1. **Data Leakage & Accuracy Paradox:** Naive evaluation on imbalanced traffic inflates accuracy while failing on minority attack classes.
2. **Lack of Risk Context:** Raw binary (`0`/`1`) labels do not quantify operational severity or guide incident response.
3. **Opaque Decisions:** Security analysts require feature-level explanations (XAI) to trust and act on automated alerts.

## 3. Dataset & Leakage-Free Preprocessing

- **Dataset Provenance:** A `35,530`-flow multi-protocol **CICIoMT2024 subset** obtained from the public HuggingFace mirror (`somnath0100/CICIoMT2024Small`), derived from the Canadian Institute for Cybersecurity (UNB) CICIoMT2024 dataset (`https://www.unb.ca/cic/datasets/iomt-dataset-2024.html`). Redistribution and usage remain subject to the original UNB CICIoMT2024 academic terms.
- **Raw vs. Processed Counts:** Raw loaded flows: `35,530` (`79` numeric/protocol features after dropping `Flow ID`, `Src IP`, `Dst IP`, `Timestamp`). After removing `17` exact duplicates, **`35,513`** unique flows remain.
- **Dataset Class Proportions:** `Normal`: `15,000` (`42.2%`), `Recon`: `8,000` (`22.5%`), `DoS`: `4,815` (`13.6%`), `DDoS`: `4,332` (`12.2%`), `MQTT`: `1,996` (`5.6%`), `Spoofing`: `1,387` (`3.9%`). *(Note: These reflect the assembled dataset subset's proportions—57.8% malicious—not real-world hospital traffic prevalence or predicted threat rates.)*
- **Splitting & Preprocessing (`ColumnTransformer` fitted strictly on Train):** Stratified `70% / 15% / 15%` split yielding `24,859` Train, `5,327` Validation, and `5,327` independent Test rows. Median imputation + `RobustScaler` for numeric features, `OrdinalEncoder` for categoricals, followed by `VarianceThreshold`, collinearity pruning (`r > 0.98`), and Random Forest feature ranking selecting the top `40` features.

## 4. Experimental Results (Independent Test Split, n = 5,327)

### 4.1 Binary Classification (Normal vs. Malicious)

| Model | Accuracy | Macro-F1 | Macro-Precision | Macro-Recall | FPR | FNR | ROC-AUC | Train Time (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression** | 0.7663 | 0.7661 | 0.7968 | 0.7902 | 0.0570 | 0.3627 | 0.5469 | 0.392 |
| **Decision Tree** | 0.9769 | 0.9764 | 0.9748 | 0.9785 | 0.0116 | 0.0315 | 0.9805 | 1.405 |
| **Random Forest** | 0.9747 | 0.9742 | 0.9718 | 0.9777 | 0.0031 | 0.0416 | 0.9981 | 1.782 |
| **XGBoost (Selected)** | **0.9882** | **0.9879** | **0.9868** | **0.9892** | **0.0045** | **0.0172** | **0.9992** | 0.934 |

### 4.2 Multiclass Classification (6 Classes)

| Model | Accuracy | Macro-F1 | Macro-Precision | Macro-Recall | FPR | FNR | ROC-AUC | Train Time (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression** | 0.4276 | 0.1980 | 0.1689 | 0.2654 | 0.1246 | 0.7346 | 0.5133 | 0.205 |
| **Decision Tree** | 0.9300 | 0.8795 | 0.8629 | 0.9170 | 0.0137 | 0.0830 | 0.9716 | 0.398 |
| **Random Forest** | 0.9551 | 0.9156 | 0.9042 | 0.9334 | 0.0092 | 0.0666 | 0.9954 | 1.060 |
| **XGBoost (Selected)** | **0.9664** | **0.9357** | **0.9371** | **0.9348** | **0.0073** | **0.0652** | **0.9977** | 3.857 |

## 5. Intelligent Cybersecurity Risk Assessment Methodology

For each predicted flow, a transparent composite score in `[0, 100]` is computed:
- **Normal Traffic:** `Risk Score = (1.0 - calibrated_confidence) * 20.0` (always `<= 20`, `Low` tier).
- **Malicious Traffic:** `Risk Score = clip(severity_weight * 65.0 + calibrated_confidence * 25.0 + flow_anomaly_context * 10.0, 0, 100)`.
- **Tiers:** `Low` (`0–24.99`), `Medium` (`25–49.99`), `High` (`50–74.99`), `Critical` (`75–100`).

## 6. Explainable AI (SHAP) Findings

Using `shap.TreeExplainer` on the selected XGBoost model across `200` test flows (`100` background samples), the top 3 global threat-driving features were:
1. `Bwd IAT Min` (mean `|SHAP| = 1.23308`)
2. `Bwd Init Win Bytes` (mean `|SHAP| = 0.759935`)
3. `Dst Port` (mean `|SHAP| = 0.737002`)

## 7. Limitations & Future Enhancements

- **Offline Subset & Provenance:** Models are evaluated on an offline `35,530`-flow subset of CICIoMT2024 rather than live hospital network taps.
- **Stratified Split & Scenario Leakage:** Because flows were streamed from `_train.pcap_Flow.csv` scenario files and split via stratified random splitting, temporally adjacent flows from the same capture session can appear in both Train and Test splits, and port features (`Dst Port`) may encode testbed service signatures.
- **Proposed Heuristic Risk Framework:** The 0–100 risk score is a proposed cybersecurity impact heuristic; **model confidence is a calibrated score, not an empirically validated attack probability**, and **risk scores do not represent clinically validated patient safety ratings**.
- **Future Work:** Official session-disjoint test captures, streaming packet-to-flow ingestion, and federated learning across healthcare sites.

---

## 8. Inference Optimization, Recorded Replay & RBAC Enhancements (`P0`–`P2`)

- **P0 — In-Memory Inference Caching:** Thread-safe caching (`src/prediction.py`) with `mtime_ns` staleness checks and automatic invalidation on retrain/re-preprocess reduced single-record latency from `32.45 ms` to `17.71 ms` (`1.83x` speedup) and achieved `61,193.5 rec/s` batch throughput (`87.05 ms` for `5,327` held-out rows, `381.2 MB` peak RSS on `8 GB` RAM).
- **P1 — Recorded Dataset Replay Simulation:** `src/replay_engine.py` and `views/dataset_replay.py` stream genuine held-out `CICIoMT2024` test records across `Normal`, `Recon`, `DoS`, `DDoS`, `MQTT`, `Spoofing`, and `Mixed Held-Out Stream` scenarios with `Start`/`Pause`/`Resume`/`Stop`/`Reset` controls, live accuracy, SHAP, defensive recommendations, and CSV/PDF export.
- **P2 — Authentication, User Management & RBAC:** `src/auth_db.py`, `src/auth_service.py`, `views/login_view.py`, and `views/user_management.py` implement SQLite persistence (`users`, `sessions`, `audit_logs`), Argon2id hashing, 5-attempt lockout, 8-hour session TTL, last-active-Admin protection, and server-side `Admin` vs `Security Analyst` authorization.
- **Verification:** `15/15` `pytest` tests and full Playwright Chromium QA (`Desktop`, `Tablet`, `Mobile`, `0` page errors) passed. See [REFERENCE_PROJECT_ANALYSIS.md](file:///Users/dreamstechnologies/StudioProjects/MLProject/documentation/REFERENCE_PROJECT_ANALYSIS.md) and [FINAL_QA_REPORT.md](file:///Users/dreamstechnologies/StudioProjects/MLProject/FINAL_QA_REPORT.md).
