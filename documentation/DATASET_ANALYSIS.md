# Dataset Analysis — Medical IoT Cybersecurity Datasets

## 1. Candidate Dataset Comparison

| Criterion | **CICIoMT2024** (Primary Target) | **WUSTL-EHMS-2020** (Secondary / Fallback) |
| :--- | :--- | :--- |
| **Institution** | Canadian Institute for Cybersecurity (CIC), UNB | Washington University in St. Louis (Prof. Raj Jain's Lab) |
| **Testbed** | 40 IoMT devices (25 real + 15 simulated) | Real-time Enhanced Healthcare Monitoring System (EHMS) testbed |
| **Protocols** | Wi-Fi, MQTT, Bluetooth Low Energy (BLE) | TCP/IP network flow (Argus) + patient biometric sensors |
| **Scale** | Millions of flow/packet records across multiple CSVs | 16,318 records (14,272 Normal ~87.5%; 2,046 Attack ~12.5%) |
| **Feature Count** | ~45–79 flow & packet statistical features (CSV/Parquet) | 44 columns (35 network metrics + 8 patient biometrics + label) |
| **Attack Categories** | 18 attacks grouped into 5 classes: DDoS, DoS, Recon, Spoofing, MQTT (+ BLE DoS) | Man-in-the-Middle (MITM): Spoofing & Data Injection |
| **Official Splits** | Provides separate train/test CSVs by protocol/attack | Single CSV; requires stratified/session-aware splitting |
| **8 GB RAM Feasibility** | Requires reproducible stratified/session-aware subsetting or chunked loading for full multi-GB CSVs | Fits completely in memory (< 10 MB CSV), fast training & SHAP |
| **Download Access** | Official UNB portal (may require registration form) / public mirrors | Direct public academic page (`cse.wustl.edu/~jain/ehms/index.html`) |

## 2. Primary vs. Fallback Selection Strategy

1. **Primary Choice — `CICIoMT2024`:** Preferred when available locally or downloadable without authentication barriers, as it supports **multiclass attack classification** across 5 IoMT-specific categories (`Benign`, `DDoS`, `DoS`, `Recon`, `Spoofing`, `MQTT`). To respect the 8 GB RAM laptop constraint, large multi-million-row CSVs are ingested using deterministic chunked sampling or official train/test CSV subsets.
2. **Secondary / Fallback Choice — `WUSTL-EHMS-2020`:** Used if `CICIoMT2024` requires manual portal authentication or exceeds local download availability. `WUSTL-EHMS-2020` provides genuine healthcare IoMT telemetry combining network flows and patient biometrics (ECG, SpO2, BP, Temp, Pulse Rate) with documented MITM attack labels (`0` = Normal, `1` = Attack, plus attack category where present).
3. **Unified Schema Adapter:** `src/data_loader.py` automatically detects whether a loaded CSV follows `CICIoMT2024`, `WUSTL-EHMS-2020`, or a custom uploaded IoMT schema, normalizing target columns (`binary_label`, `attack_category`) without altering original feature values.

## 3. Data Quality & Leakage Considerations

- **Class Imbalance:** Both datasets exhibit significant class imbalance (e.g., ~87.5% normal vs ~12.5% attack in `WUSTL-EHMS-2020`; heavy dominance of volumetric DDoS/DoS in `CICIoMT2024`). Therefore, **Macro F1-score** and **per-class Recall/FPR/FNR** are mandatory alongside Accuracy.
- **Infinite & Missing Values:** Flow-rate features (`Rate`, `Load`, `Bytes/s`) frequently contain `inf`, `-inf`, or `NaN` when `Dur == 0`. These must be converted to `NaN` and imputed using statistics learned **only** on the training split.
- **Identifier Leakage:** Columns such as `SrcMac`, `DstMac`, `SrcAddr`, `DstAddr`, `Flgs` (when encoding attacker MACs), or timestamp/flow-ID columns must be dropped before training so models learn behavioral traffic patterns rather than memorizing testbed IP/MAC addresses.
