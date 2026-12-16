"""Main Streamlit Application — Medical IoT Security Assessment Framework."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from components.theme import inject_nids_theme
from config.settings import (
    AUTH_DB_PATH,
    DATASET_PROFILE_FILENAME,
    DATASETS_RAW_DIR,
    MODELS_DIR,
    THEME,
)
from src.auth_service import (
    authorize,
    has_permission,
    logout_session,
    try_env_admin_bootstrap,
    validate_session,
)
from src.data_loader import discover_available_datasets, load_csv_dataset
from src.explainable_ai import load_shap_summary
from src.model_training import load_evaluation_summary
from views.dataset_management import render_dataset_management
from views.dataset_replay import render_dataset_replay
from views.explainable_ai_view import render_explainable_ai_view
from views.login_view import render_login_screen
from views.model_training_lab import render_model_training_lab
from views.overview_dashboard import render_overview_dashboard
from views.preprocessing_studio import render_preprocessing_studio
from views.security_reports import render_security_reports
from views.threat_prediction import render_threat_prediction
from views.user_management import render_user_management

st.set_page_config(
    page_title="Medical IoT Security Assessment | NIDS",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_nids_theme()
try_env_admin_bootstrap(AUTH_DB_PATH)


def _bootstrap_persisted_state() -> None:
    """Load persisted dataset profile, evaluation summary, and SHAP summary if available."""
    if "dataset_profile" not in st.session_state:
        prof_path = MODELS_DIR / DATASET_PROFILE_FILENAME
        if prof_path.exists():
            st.session_state["dataset_profile"] = json.loads(prof_path.read_text(encoding="utf-8"))

    if "eval_summary" not in st.session_state:
        st.session_state["eval_summary"] = load_evaluation_summary(MODELS_DIR)

    if "shap_summary" not in st.session_state:
        st.session_state["shap_summary"] = load_shap_summary(MODELS_DIR)

    if "active_df" not in st.session_state:
        datasets = discover_available_datasets(DATASETS_RAW_DIR)
        if datasets:
            try:
                df, _ = load_csv_dataset(datasets[0])
                st.session_state["active_df"] = df
            except Exception:
                st.session_state["active_df"] = None


# Authentication gate
auth_token = st.session_state.get("auth_token")
current_user = validate_session(auth_token, db_path=AUTH_DB_PATH)
if current_user is None:
    st.session_state.pop("auth_token", None)
    st.session_state.pop("auth_user", None)
    render_login_screen()
    st.stop()

st.session_state["auth_user"] = current_user
_bootstrap_persisted_state()

# Role-filtered navigation definitions (label, page_key, required_permission)
ALL_NAV_ROUTES = [
    ("📊 Security Overview", "Security Overview", "view_dashboard"),
    ("🎬 Dataset Replay", "Dataset Replay", "run_replay"),
    ("🗂️ Dataset Management", "Dataset Management", "manage_datasets"),
    ("⚙️ Data Preprocessing", "Data Preprocessing", "run_preprocessing"),
    ("🤖 Model Training & Eval", "Model Training & Eval", "view_model_eval"),
    ("🛡️ Threat Prediction & Risk", "Threat Prediction & Risk", "run_prediction"),
    ("🔍 Explainable AI (SHAP)", "Explainable AI (SHAP)", "view_xai"),
    ("📄 Security Reports", "Security Reports", "export_reports"),
    ("👥 User Management & Audit", "User Management & Audit", "manage_users"),
]

NAV_ITEMS = {
    label: (page_key, perm)
    for label, page_key, perm in ALL_NAV_ROUTES
    if has_permission(current_user["role"], perm)
}

with st.sidebar:
    st.markdown(
        f"""
        <div style="padding: 8px 4px 14px 4px; border-bottom: 1px solid {THEME['border']}; margin-bottom: 12px;">
            <div style="font-size: 1.15rem; font-weight: 700; color: {THEME['text_primary']};">🛡️ IoMT NIDS</div>
            <div style="font-size: 0.78rem; color: {THEME['text_secondary']};">Medical IoT Security Assessment</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    role_label = "ADMIN" if current_user["role"] == "admin" else "SECURITY ANALYST"
    role_color = THEME["accent_purple"] if current_user["role"] == "admin" else THEME["accent_cyan"]
    st.markdown(
        f"""
        <div class="nids-card" style="padding: 10px 12px; margin-bottom: 12px;">
            <div style="font-size: 0.85rem; font-weight: 600; color: {THEME['text_primary']};">{current_user['full_name']}</div>
            <div style="font-size: 0.75rem; color: {THEME['text_secondary']};">@{current_user['username']} &nbsp;•&nbsp;
                <span style="color: {role_color}; font-weight: 700;">{role_label}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    selected_nav = st.radio(
        "Navigation",
        options=list(NAV_ITEMS.keys()),
        label_visibility="collapsed",
    )
    page, required_perm = NAV_ITEMS[selected_nav]

    if st.button("Sign Out", width="stretch"):
        logout_session(auth_token, db_path=AUTH_DB_PATH)
        st.session_state.pop("auth_token", None)
        st.session_state.pop("auth_user", None)
        st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)
    eval_sum = st.session_state.get("eval_summary")
    status_color = THEME["normal_green"] if eval_sum else THEME["medium_amber"]
    status_text = "Models Ready & Evaluated" if eval_sum else "Awaiting Model Training"
    st.markdown(
        f"""
        <div class="nids-card" style="padding: 12px;">
            <div style="font-size: 0.75rem; color: {THEME['text_secondary']};">System Status</div>
            <div style="font-size: 0.85rem; font-weight: 600; color: {status_color}; margin-top: 4px;">● {status_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# Server-side RBAC enforcement before rendering any page
try:
    authorize(auth_token, required_perm, db_path=AUTH_DB_PATH, resource=page)
except PermissionError as exc:
    st.error(str(exc))
    st.stop()

dataset_profile = st.session_state.get("dataset_profile")
eval_summary = st.session_state.get("eval_summary")
shap_summary = st.session_state.get("shap_summary")
active_df = st.session_state.get("active_df")

if page == "Security Overview":
    render_overview_dashboard(dataset_profile, eval_summary, active_df)
elif page == "Dataset Replay":
    render_dataset_replay(eval_summary, dataset_profile, shap_summary, active_df)
elif page == "Dataset Management":
    render_dataset_management()
elif page == "Data Preprocessing":
    render_preprocessing_studio()
elif page == "Model Training & Eval":
    render_model_training_lab(eval_summary)
elif page == "Threat Prediction & Risk":
    render_threat_prediction(eval_summary)
elif page == "Explainable AI (SHAP)":
    render_explainable_ai_view(eval_summary, shap_summary)
elif page == "Security Reports":
    render_security_reports(dataset_profile, eval_summary, shap_summary)
elif page == "User Management & Audit":
    render_user_management(auth_token)
