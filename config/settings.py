"""Centralized configuration, paths, design tokens, and risk-scoring parameters."""

from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
AUTH_DB_PATH = DATA_DIR / "iomt_security.db"
DATASETS_RAW_DIR = BASE_DIR / "datasets" / "raw"
DATASETS_PROCESSED_DIR = BASE_DIR / "datasets" / "processed"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"
DOCUMENTATION_DIR = BASE_DIR / "documentation"

# Reproducibility & Resource Limits (8 GB RAM laptop friendly)
RANDOM_STATE = 42
MAX_IN_MEMORY_ROWS = 250_000
SHAP_BACKGROUND_SAMPLES = 100
SHAP_EXPLAIN_SAMPLES = 200
TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15

# Model Registry Filenames
PREPROCESSOR_FILENAME = "preprocessor.joblib"
BINARY_MODEL_PREFIX = "binary_"
MULTICLASS_MODEL_PREFIX = "multiclass_"
EVALUATION_SUMMARY_FILENAME = "evaluation_summary.json"
DATASET_PROFILE_FILENAME = "dataset_profile.json"
SHAP_SUMMARY_FILENAME = "shap_summary.json"

# Dark NIDS UI Design Tokens (matching enterprise dark cybersecurity theme)
THEME = {
    "bg_primary": "#0B1120",
    "bg_surface": "#111827",
    "bg_surface_alt": "#161F33",
    "border": "#1F2937",
    "text_primary": "#F9FAFB",
    "text_secondary": "#9CA3AF",
    "text_muted": "#6B7280",
    "accent_blue": "#3B82F6",
    "accent_cyan": "#06B6D4",
    "accent_purple": "#8B5CF6",
    "normal_green": "#10B981",
    "medium_amber": "#F59E0B",
    "high_orange": "#F97316",
    "critical_red": "#EF4444",
}

# Attack Category Severity Weights (0.0 to 1.0) based on cybersecurity CIA triad impact
# Documented in documentation/PROJECT_ANALYSIS.md & SYSTEM_ARCHITECTURE.md
ATTACK_SEVERITY_WEIGHTS = {
    "normal": 0.00,
    "benign": 0.00,
    "recon": 0.45,
    "reconnaissance": 0.45,
    "port_scan": 0.45,
    "ping_sweep": 0.40,
    "os_scan": 0.45,
    "vuln_scan": 0.50,
    "spoofing": 0.75,
    "arp_spoofing": 0.75,
    "mitm": 0.85,
    "data_injection": 0.90,
    "mqtt": 0.80,
    "malformed_data": 0.78,
    "dos": 0.88,
    "ddos": 0.95,
    "attack": 0.82,
    "malicious": 0.82,
    "unknown_attack": 0.75,
}

# Risk Tier Thresholds (0 - 100)
RISK_TIERS = [
    (0, 24.99, "Low", THEME["normal_green"]),
    (25, 49.99, "Medium", THEME["medium_amber"]),
    (50, 74.99, "High", THEME["high_orange"]),
    (75, 100.0, "Critical", THEME["critical_red"]),
]

# Defensive Recommendations mapped by attack category
DEFENSIVE_RECOMMENDATIONS = {
    "normal": [
        "Continue passive flow telemetry monitoring and baseline profiling.",
        "Maintain regular firmware integrity checks and TLS/mTLS certificate rotation.",
    ],
    "ddos": [
        "Enable rate limiting and SYN/UDP flood protection at the IoMT gateway.",
        "Isolate affected medical VLAN segments and apply upstream traffic scrubbing.",
        "Verify gateway CPU/memory headroom to prevent clinical telemetry loss.",
    ],
    "dos": [
        "Throttle abnormal packet/connection rates from the offending source MAC/IP.",
        "Configure connection timeouts and QoS prioritization for critical medical telemetry.",
    ],
    "mqtt": [
        "Enforce MQTT broker authentication (mTLS / client certificates) and topic ACLs.",
        "Validate MQTT payload schemas and limit max packet size & connect rate.",
    ],
    "spoofing": [
        "Enable Dynamic ARP Inspection (DAI) and DHCP snooping on healthcare switches.",
        "Bind static ARP entries or 802.1X port-based authentication for IoMT devices.",
    ],
    "mitm": [
        "Enforce end-to-end TLS 1.3 encryption between medical sensors and gateway.",
        "Audit gateway routing tables and deploy certificate pinning on IoMT clients.",
        "Cross-check anomalous biometric/network correlations before clinical display.",
    ],
    "recon": [
        "Block unauthorized ICMP/port-scanning probes at the internal firewall.",
        "Segment IoMT devices into dedicated micro-segmented VLANs with least-privilege ACLs.",
    ],
    "attack": [
        "Quarantine the suspicious source endpoint and inspect recent flow logs.",
        "Verify device firmware integrity and escalate to healthcare SOC team.",
    ],
}
