"""Dark NIDS Cybersecurity UI Theme, CSS tokens, KPI cards, and status badges."""

from __future__ import annotations

import streamlit as st

from config.settings import THEME


def inject_nids_theme() -> None:
    """Inject enterprise dark-navy NIDS CSS styling matching the reference layout."""
    st.markdown(
        f"""
        <style>
        /* Main canvas & typography */
        .stApp {{
            background-color: {THEME['bg_primary']};
            color: {THEME['text_primary']};
        }}
        section[data-testid="stSidebar"] {{
            background-color: #080D1A;
            border-right: 1px solid {THEME['border']};
        }}
        section[data-testid="stSidebar"] * {{
            color: {THEME['text_primary']};
        }}

        /* Reduce unnecessary top whitespace & improve mobile typography */
        .block-container {{
            padding-top: 1.5rem !important;
            padding-bottom: 2rem !important;
        }}
        @media (max-width: 1024px) {{
            [data-testid="stHorizontalBlock"] {{
                flex-wrap: wrap !important;
                gap: 0.75rem !important;
            }}
            [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
                min-width: 180px !important;
                flex: 1 1 45% !important;
            }}
        }}
        @media (max-width: 768px) {{
            h1, h2 {{
                font-size: 1.35rem !important;
            }}
            .nids-kpi-value {{
                font-size: 1.4rem !important;
            }}
            .nids-kpi-card {{
                min-height: 92px !important;
                margin-bottom: 8px !important;
            }}
        }}

        /* Hide default Streamlit header clutter while keeping sidebar toggle */
        header[data-testid="stHeader"] {{
            background-color: rgba(11, 17, 32, 0.85);
            border-bottom: 1px solid {THEME['border']};
        }}

        /* Card containers */
        [data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {THEME['bg_surface']};
            border: 1px solid {THEME['border']} !important;
            border-radius: 10px !important;
            padding: 12px 16px !important;
        }}
        .nids-card {{
            background-color: {THEME['bg_surface']};
            border: 1px solid {THEME['border']};
            border-radius: 10px;
            padding: 16px 18px;
            margin-bottom: 12px;
        }}
        .nids-kpi-card {{
            background-color: {THEME['bg_surface']};
            border: 1px solid {THEME['border']};
            border-radius: 10px;
            padding: 14px 16px;
            min-height: 112px;
        }}
        .nids-kpi-label {{
            font-size: 0.80rem;
            color: {THEME['text_secondary']};
            font-weight: 500;
            margin-bottom: 6px;
        }}
        .nids-kpi-value {{
            font-size: 1.75rem;
            font-weight: 700;
            color: {THEME['text_primary']};
            line-height: 1.15;
        }}
        .nids-kpi-sub {{
            font-size: 0.78rem;
            margin-top: 8px;
            font-weight: 500;
        }}

        /* Section headers */
        .nids-section-title {{
            font-size: 1.02rem;
            font-weight: 600;
            color: {THEME['text_primary']};
            margin-bottom: 8px;
        }}

        /* Risk Badges */
        .risk-badge {{
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
        }}
        .risk-low {{ background-color: rgba(16, 185, 129, 0.16); color: {THEME['normal_green']}; border: 1px solid rgba(16, 185, 129, 0.4); }}
        .risk-medium {{ background-color: rgba(245, 158, 11, 0.16); color: {THEME['medium_amber']}; border: 1px solid rgba(245, 158, 11, 0.4); }}
        .risk-high {{ background-color: rgba(249, 115, 22, 0.16); color: {THEME['high_orange']}; border: 1px solid rgba(249, 115, 22, 0.4); }}
        .risk-critical {{ background-color: rgba(239, 68, 68, 0.16); color: {THEME['critical_red']}; border: 1px solid rgba(239, 68, 68, 0.4); }}

        /* Buttons & inputs */
        .stButton > button[kind="primary"] {{
            background-color: {THEME['accent_blue']};
            border: none;
            border-radius: 8px;
            font-weight: 600;
        }}
        .stDataFrame {{
            border: 1px solid {THEME['border']};
            border-radius: 8px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtitle: str, sub_color: str = THEME["accent_cyan"]) -> None:
    """Render a dark NIDS KPI card."""
    st.markdown(
        f"""
        <div class="nids-kpi-card">
            <div class="nids-kpi-label">{label}</div>
            <div class="nids-kpi-value">{value}</div>
            <div class="nids-kpi-sub" style="color: {sub_color};">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_risk_badge(risk_level: str) -> str:
    lvl = risk_level.strip().lower()
    cls = {
        "low": "risk-low",
        "medium": "risk-medium",
        "high": "risk-high",
        "critical": "risk-critical",
    }.get(lvl, "risk-medium")
    return f'<span class="risk-badge {cls}">{risk_level}</span>'
