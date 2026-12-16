# Commercial Product Roadmap — IoMT Shield SOC

**Disclaimer:** Current billing (`Starter`, `Pro SOC`, `Enterprise`) and usage quotas are **simulated locally in SQLite** for academic and prototype demonstration. No real payment gateways or certified clinical/hospital production deployments are claimed.

## Current Prototype (v2.0)
- Single-workspace B2B Healthcare Cybersecurity SaaS (`React + FastAPI + SQLite + XGBoost/SHAP`).
- `Starter` (\$0 Academic / 10k flows), `Pro SOC` (\$299/mo Simulated / 100k flows), `Enterprise` (Unlimited).
- Atomic SQLite monthly usage metering (`flows_analyzed`, `replay_runs`, `reports_exported`).

## Future Commercial Phases
1. **Phase A (Multi-Facility & SSO):** SAML 2.0 / OIDC hospital SSO, isolated organization workspaces, and PostgreSQL persistence.
2. **Phase B (Live Edge Collector):** Dedicated passive SPAN/TAP appliance running CICFlowMeter-compatible feature extraction for real hospital VLANs.
3. **Phase C (Compliance & Billing):** Automated HIPAA/NIST CSF audit mapping, Stripe metered billing, and HL7/FHIR-aware gateway telemetry.
