# Project Analysis — Medical IoT Security Assessment Framework

## 1. Project Overview

- **Project Title:** Medical IoT Security Assessment: An Intelligent Framework for Evaluating Cybersecurity Risks in Connected Healthcare Devices
- **Domain:** Cybersecurity, Internet of Medical Things (IoMT), Machine Learning, Intelligent Cybersecurity Risk Assessment, Explainable Artificial Intelligence (XAI)
- **Target Scope:** Purely software-based, locally executable, dataset-driven cybersecurity analytics and risk assessment platform suitable for final-year academic submission, live demonstration, and technical viva.

## 2. Problem Statement

Connected healthcare environments rely on heterogeneous Internet of Medical Things (IoMT) devices—such as infusion pumps, patient monitors, ECG/SpO2 sensors, and smart gateways—communicating over Wi-Fi, MQTT, BLE, and TCP/IP networks. Unlike traditional enterprise IT systems, IoMT devices have constrained compute, limited patchability, and long operational lifespans, making them vulnerable to Denial-of-Service (DoS/DDoS), Reconnaissance, Spoofing, Man-in-the-Middle (MITM), and MQTT protocol attacks.

Traditional signature-based Intrusion Detection Systems (IDS) struggle against evolving attack variants and zero-day traffic patterns, while standard Machine Learning (ML) classifiers often output opaque binary or multiclass labels without:
1. Quantifying the **operational cybersecurity risk** posed by a detected anomaly,
2. Explaining **which network traffic features** drove the classification (Explainable AI), or
3. Preventing **data leakage** and class-imbalance inflation during evaluation.

## 3. Core Objectives

1. **Dataset-Driven Threat Detection:** Ingest and validate real, publicly available IoMT network traffic datasets (`CICIoMT2024` as primary; `WUSTL-EHMS-2020` as secondary/fallback) without requiring physical hardware or paid external APIs.
2. **Leakage-Free Preprocessing & Feature Engineering:** Build a reusable `scikit-learn` preprocessing pipeline (fitted strictly on training splits) supporting infinite/missing value handling, duplicate removal, categorical encoding, scaling, and feature selection.
3. **Multi-Model ML Benchmarking:** Train and compare **Decision Tree**, **Random Forest**, **XGBoost**, and **Logistic Regression** (baseline) for both **Binary** (Normal vs. Malicious) and **Multiclass** (Attack Category) classification, selecting models by **Macro F1-score** and threat-detection recall rather than accuracy alone.
4. **Intelligent Cybersecurity Risk Assessment:** Translate model predictions, calibrated confidence, attack category severity, and traffic anomaly indicators into an interpretable **0–100 Risk Score** mapped to `Low`, `Medium`, `High`, and `Critical` tiers, paired with defensive security recommendations.
5. **Explainable AI (XAI):** Integrate **SHAP** (`TreeExplainer` for tree ensembles, `LinearExplainer` for Logistic Regression) to provide global feature importance and per-record human-readable explanations.
6. **Interactive Enterprise Cybersecurity Dashboard & Reporting:** Deliver a dark-themed NIDS-style Streamlit dashboard with CSV/PDF security assessment report export.

## 4. Technical Feasibility & Environment Analysis

| Resource / Constraint | Observed Environment | Engineering Decision |
| :--- | :--- | :--- |
| **Operating System** | macOS 26.6 (Apple Silicon / Homebrew) | Local execution via Python `.venv` |
| **System Memory** | 8 GB RAM (`8,589,934,592` bytes) | Chunked CSV inspection, `float32` downcasting where safe, reproducible stratified/session-aware sampling for multi-million-row datasets, `TreeExplainer` background subsampling |
| **Python Runtime** | System has Python 3.15.2 | Install Python 3.12 via Homebrew (`python@3.12`) for full prebuilt wheel compatibility with `shap`, `numba`, `xgboost`, `scikit-learn`, and `streamlit` |
| **Hardware / Network** | No physical IoMT hardware; local execution | 100% software-based using real benchmark IoMT CSV datasets |

## 5. Attack Detection vs. Attack Classification vs. Risk Assessment

A key academic distinction in this framework is the separation of three progressive intelligence layers:

1. **Attack Detection (Binary Classification):** Answers *"Is this network flow benign or malicious?"* (`Normal` vs. `Malicious`). Optimizes for high Recall (minimizing False Negatives) and low False Positive Rate (FPR).
2. **Attack Classification (Multiclass Classification):** Answers *"Which specific attack family or vector is occurring?"* (e.g., `DDoS`, `DoS`, `Recon`, `Spoofing`, `MQTT`, or `MITM`).
3. **Cybersecurity Risk Assessment (Decision Layer):** Answers *"How severe is this event and what defensive action is warranted?"* Combines:
   - Predicted attack category's documented **severity weight** (e.g., DoS/DDoS and MITM data-injection disrupt availability/integrity more severely than passive Reconnaissance),
   - **Calibrated model confidence** (using `CalibratedClassifierCV` or probability calibration checks so confidence is not blindly treated as true posterior probability),
   - **Traffic intensity / anomaly context** (optional bounded modifier when flow rate/byte anomalies are extreme).

> **Academic Integrity Boundary:** Risk scores represent *network cybersecurity risk* derived from flow-level telemetry and documented attack-impact heuristics. They do **not** represent clinically validated patient safety or medical device FDA/ISO-14971 clinical risk scores.

## 6. Meaningful Academic Contributions

1. **End-to-End Unified Pipeline:** Bridges raw IoMT traffic ingestion, leakage-free ML classification, calibrated risk scoring, and SHAP explainability in one modular local application.
2. **Macro-F1 & Calibration-Aware Risk Scoring:** Addresses the accuracy paradox in imbalanced IoMT datasets by prioritizing Macro F1-score and calibrating confidence before risk aggregation.
3. **Transparent Dual-Dataset Support:** Supports both `CICIoMT2024` (multi-protocol Wi-Fi/MQTT/BLE IoMT traffic) and `WUSTL-EHMS-2020` (network flow + patient biometric telemetry for MITM detection) through a unified schema adapter.
