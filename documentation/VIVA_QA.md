# Technical Viva Questions & Answers

**Q1. Why did you choose Macro F1-score instead of Accuracy for model selection?**
- Medical IoT cybersecurity datasets are heavily imbalanced (e.g., volumetric DDoS/DoS/Normal vs minority Spoofing and MQTT classes in CICIoMT2024). A naive classifier predicting all traffic as Normal achieves high accuracy while missing every attack. Macro F1-score weights each class equally, penalizing poor minority-class attack recall and precision.

**Q2. How did you prevent data leakage in your preprocessing pipeline?**
- We split the dataset into Train (70%), Validation (15%), and Test (15%) **before** fitting any `SimpleImputer`, `RobustScaler`, `OrdinalEncoder`, or feature selector (`VarianceThreshold`, correlation pruning, and Random Forest ranking). All transformers are fitted strictly on `X_train` and applied via `.transform()` to validation and test splits. We also drop testbed identifier columns (MACs, IPs, timestamps) so models cannot memorize lab addresses.

**Q3. What is the difference between Attack Detection, Attack Classification, and Risk Assessment?**
- *Attack Detection* is binary (`Normal` vs `Malicious`). *Attack Classification* is multiclass (identifying `DDoS`, `DoS`, `MQTT`, `Recon`, `Spoofing`, or `MITM`). *Risk Assessment* translates the predicted category, calibrated model confidence, and traffic anomaly context into an actionable 0–100 score (`Low`, `Medium`, `High`, `Critical`) with defensive recommendations.

**Q4. Why calibrate model probabilities before computing risk scores?**
- Tree ensembles and margin classifiers often output uncalibrated confidence scores that over- or under-estimate true posterior likelihood. Applying Platt sigmoid calibration (`CalibratedClassifierCV` on the validation set) aligns confidence closer to empirical probability.

**Q5. How does SHAP work in your framework without exhausting laptop RAM?**
- We persist the raw uncalibrated tree model alongside the calibrated serving model and use `shap.TreeExplainer` with bounded background (`100` rows) and explanation (`200` rows) samples, avoiding expensive `KernelExplainer` calls on large datasets.

**Q6. Do your risk scores represent clinical patient safety risk?**
- No. As explicitly documented in our UI and PDF reports, the 0–100 risk score measures **network cybersecurity impact** from flow-level telemetry heuristics and does not represent clinically validated patient safety risk.

**Q7. How does your Recorded Dataset Replay differ from synthetic traffic generators or live hospital monitoring?**
- Unlike synthetic generators (which use random ranges that often fail to match trained feature distributions), our replay module streams **genuine held-out `CICIoMT2024` test records** (`15%` unseen split), strips ground-truth labels prior to inference, and evaluates predictions post-hoc. It is explicitly labeled as a hardware-free recorded replay, not live medical device monitoring.

**Q8. How is Role-Based Access Control (RBAC) enforced securely?**
- Passwords are hashed with **Argon2id** (`argon2-cffi`), sessions use SHA-256-hashed cryptographic tokens with 8-hour expiration, repeated failed logins trigger a 15-minute lockout after 5 attempts, SQLite queries are strictly parameterized, and permissions (`Admin` vs `Security Analyst`) are enforced **server-side** via `authorize()` in `src/auth_service.py`—not merely by hiding sidebar links.
