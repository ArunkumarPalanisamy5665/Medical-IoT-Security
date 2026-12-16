"""Login and Initial Administrator Setup Views (Dark NIDS Theme)."""

from __future__ import annotations

import streamlit as st

from config.settings import AUTH_DB_PATH, THEME
from src.auth_service import (
    authenticate_user,
    bootstrap_initial_admin,
    needs_initial_admin,
)


def render_login_screen() -> None:
    """Render either the first-run Initial Admin Setup or the Login form."""
    _, center_col, _ = st.columns([1.0, 1.35, 1.0])
    with center_col:
        st.markdown(
            f"""
            <div style="text-align:center; padding: 24px 0 14px 0;">
                <div style="font-size: 2.2rem;">🛡️</div>
                <div style="font-size: 1.55rem; font-weight: 700; color: {THEME['text_primary']};">
                    Medical IoT Security Assessment
                </div>
                <div style="font-size: 0.88rem; color: {THEME['text_secondary']}; margin-top: 4px;">
                    IoMT Network Intrusion Detection &amp; Risk Analytics Console
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if needs_initial_admin(AUTH_DB_PATH):
            with st.container(border=True):
                st.markdown("### Initial Administrator Setup")
                st.caption(
                    "No user accounts exist yet. Create the initial Administrator account to initialize the RBAC database."
                )
                with st.form("initial_admin_form"):
                    username = st.text_input("Admin Username", value="admin", max_chars=32)
                    full_name = st.text_input("Full Name", value="Security Administrator")
                    pw1 = st.text_input("Password (min 8 characters)", type="password")
                    pw2 = st.text_input("Confirm Password", type="password")
                    submitted = st.form_submit_button("Create Administrator Account", type="primary", width="stretch")

                if submitted:
                    if pw1 != pw2:
                        st.error("Passwords do not match.")
                        return
                    try:
                        bootstrap_initial_admin(username, full_name, pw1, db_path=AUTH_DB_PATH)
                        token, user_info = authenticate_user(username, pw1, db_path=AUTH_DB_PATH)
                        st.session_state["auth_token"] = token
                        st.session_state["auth_user"] = user_info
                        st.success("Administrator account created. Signing in...")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
            return

        with st.container(border=True):
            st.markdown("### Sign In")
            st.caption("Authorized personnel only. All login attempts and privileged actions are audited.")
            with st.form("login_form"):
                username = st.text_input("Username", placeholder="Enter username")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                submitted = st.form_submit_button("Sign In", type="primary", width="stretch")

            if submitted:
                try:
                    token, user_info = authenticate_user(username, password, db_path=AUTH_DB_PATH)
                    st.session_state["auth_token"] = token
                    st.session_state["auth_user"] = user_info
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
