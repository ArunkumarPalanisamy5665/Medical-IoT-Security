"""Intelligent Cybersecurity Risk Assessment Engine (0-100 scoring & recommendations)."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List

from config.settings import (
    ATTACK_SEVERITY_WEIGHTS,
    DEFENSIVE_RECOMMENDATIONS,
    RISK_TIERS,
)


@dataclass
class RiskAssessmentResult:
    risk_score: float
    risk_level: str
    risk_color: str
    severity_weight: float
    calibrated_confidence: float
    traffic_anomaly_modifier: float
    explanation: str
    recommendations: List[str]
    disclaimer: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _resolve_severity_weight(attack_category: str, is_malicious: bool) -> float:
    if not is_malicious:
        return 0.0
    key = str(attack_category).strip().lower().replace(" ", "_")
    if key in ATTACK_SEVERITY_WEIGHTS:
        return ATTACK_SEVERITY_WEIGHTS[key]
    for pattern, weight in ATTACK_SEVERITY_WEIGHTS.items():
        if pattern in key:
            return weight
    return ATTACK_SEVERITY_WEIGHTS["unknown_attack"]


def _resolve_recommendations(attack_category: str, is_malicious: bool) -> List[str]:
    if not is_malicious:
        return DEFENSIVE_RECOMMENDATIONS["normal"]
    key = str(attack_category).strip().lower().replace(" ", "_")
    for pattern, recs in DEFENSIVE_RECOMMENDATIONS.items():
        if pattern != "normal" and pattern in key:
            return recs
    return DEFENSIVE_RECOMMENDATIONS["attack"]


def _map_risk_tier(score: float) -> tuple[str, str]:
    for low, high, label, color in RISK_TIERS:
        if low <= score <= high:
            return label, color
    return "Critical", RISK_TIERS[-1][3]


def compute_risk_assessment(
    is_malicious: bool,
    attack_category: str,
    model_confidence: float,
    anomaly_context_score: float = 0.0,
) -> RiskAssessmentResult:
    """
    Compute transparent cybersecurity risk score in [0, 100]:

    - For Normal traffic:
        Risk Score = (1.0 - calibrated_confidence) * 20.0  (bounded <= 20, Low tier)
    - For Malicious traffic:
        Base Impact = severity_weight * 65.0
        Confidence Factor = calibrated_confidence * 25.0
        Traffic Anomaly Modifier = clip(anomaly_context_score, 0, 1) * 10.0
        Risk Score = clip(Base Impact + Confidence Factor + Traffic Anomaly Modifier, 0, 100)
    """
    conf = float(min(max(model_confidence, 0.0), 1.0))
    anom = float(min(max(anomaly_context_score, 0.0), 1.0))
    sev = _resolve_severity_weight(attack_category, is_malicious)

    if not is_malicious:
        raw_score = (1.0 - conf) * 20.0
        explanation = (
            f"Traffic classified as Normal with {conf * 100:.1f}% calibrated confidence. "
            f"Residual uncertainty contributes a baseline risk score of {raw_score:.1f}/100."
        )
    else:
        raw_score = (sev * 65.0) + (conf * 25.0) + (anom * 10.0)
        explanation = (
            f"Detected '{attack_category}' threat (severity weight {sev:.2f}) with "
            f"{conf * 100:.1f}% calibrated confidence and {anom * 100:.0f}% flow-anomaly context, "
            f"yielding a composite cybersecurity risk score of {min(raw_score, 100.0):.1f}/100."
        )

    final_score = round(float(min(max(raw_score, 0.0), 100.0)), 2)
    tier_label, tier_color = _map_risk_tier(final_score)
    recs = _resolve_recommendations(attack_category, is_malicious)

    return RiskAssessmentResult(
        risk_score=final_score,
        risk_level=tier_label,
        risk_color=tier_color,
        severity_weight=round(sev, 3),
        calibrated_confidence=round(conf, 4),
        traffic_anomaly_modifier=round(anom, 3),
        explanation=explanation,
        recommendations=recs,
        disclaimer=(
            "Note: Risk scores reflect network cybersecurity impact heuristics derived from "
            "flow telemetry and do not represent clinically validated patient safety risk."
        ),
    )
