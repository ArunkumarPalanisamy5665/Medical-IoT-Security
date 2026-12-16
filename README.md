# Medical IoT Security Assessment: An Intelligent Framework for Evaluating Cybersecurity Risks in Connected Healthcare Devices

Enterprise-grade, hardware-free **B2B Healthcare Cybersecurity SaaS** prototype combining a **React + TypeScript + Tailwind CSS + Apache ECharts** interface with a **Python FastAPI** backend, leakage-free **Machine Learning** (`LR`, `DT`, `RF`, `XGBoost`), **SHAP Explainable AI**, **SSE Recorded Dataset Replay**, **0–100 Cybersecurity Risk Scoring**, **Argon2id + HttpOnly Cookie RBAC**, and **Simulated SaaS Billing & Usage Metering** (`Starter` / `Pro SOC` / `Enterprise`).

> **Scope & Disclaimer:** Strictly dataset-based (`CICIoMT2024` subset, `35,530` flows). Recorded Dataset Replay uses held-out test records—not live medical device monitoring. Risk scores are cybersecurity impact heuristics, not clinical patient safety ratings.

## Quickstart

### Production SaaS (Single Command)
```bash
./start.sh
```
Opens **React + FastAPI SaaS** at `http://localhost:8000` (Public Landing `/`, Pricing `/pricing`, Sign In `/login`, SOC Console `/app/overview`).

### Development Mode (FastAPI + Vite HMR)
```bash
./start.sh --dev
```

### Streamlit Fallback
```bash
./start.sh --streamlit
```

## Verification
```bash
.venv/bin/pytest -v                         # 18 passed (ML, Replay, Auth/RBAC, FastAPI, Quotas)
cd frontend && npx tsc --noEmit && npm run build
.venv/bin/python scripts/qa_react_playwright.py
```
