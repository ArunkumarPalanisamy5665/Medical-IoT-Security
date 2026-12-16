"""Admin-Only User Management & Security Audit Logs View."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from config.settings import AUTH_DB_PATH
from src.auth_service import (
    admin_reset_password,
    authorize,
    create_user,
    get_audit_logs,
    list_users,
    update_user_account,
)


def render_user_management(auth_token: str | None) -> None:
    st.markdown("## User Management & Security Audit Logs")
    st.caption("Manage Admin and Security Analyst accounts, enforce access controls, and inspect security audit events.")

    try:
        authorize(auth_token, "manage_users", db_path=AUTH_DB_PATH, resource="user_management_view")
    except PermissionError as exc:
        st.error(str(exc))
        return

    tab_users, tab_audit = st.tabs(["User Accounts", "Security Audit Logs"])

    with tab_users:
        users = list_users(auth_token, db_path=AUTH_DB_PATH)
        users_df = pd.DataFrame(users)
        if not users_df.empty:
            users_df["Status"] = users_df["is_active"].map({1: "Active", 0: "Deactivated"})
            st.dataframe(
                users_df[["id", "username", "full_name", "role", "Status", "failed_attempts", "locked_until", "created_at"]],
                width="stretch",
                hide_index=True,
            )

        c_create, c_manage = st.columns(2)
        with c_create:
            with st.container(border=True):
                st.markdown("#### Create New User")
                with st.form("create_user_form"):
                    new_user = st.text_input("Username", max_chars=32)
                    new_name = st.text_input("Full Name")
                    new_role = st.selectbox("Role", options=["analyst", "admin"], format_func=lambda r: "Security Analyst" if r == "analyst" else "Admin")
                    new_pw = st.text_input("Initial Password (min 8 chars)", type="password")
                    create_btn = st.form_submit_button("Create Account", type="primary")
                if create_btn:
                    try:
                        created = create_user(auth_token, new_user, new_name, new_role, new_pw, db_path=AUTH_DB_PATH)
                        st.success(f"Created user `{created['username']}` ({created['role']}).")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

        with c_manage:
            with st.container(border=True):
                st.markdown("#### Edit Account / Reset Password")
                if users:
                    user_map = {f"{u['username']} ({u['role']})": u for u in users}
                    sel_label = st.selectbox("Select User", options=list(user_map.keys()))
                    sel_u = user_map[sel_label]

                    with st.form("edit_user_form"):
                        edit_role = st.selectbox(
                            "Role",
                            options=["analyst", "admin"],
                            index=0 if sel_u["role"] == "analyst" else 1,
                        )
                        edit_active = st.checkbox("Account Active", value=bool(sel_u["is_active"]))
                        save_btn = st.form_submit_button("Update Role & Status")
                    if save_btn:
                        try:
                            update_user_account(
                                auth_token,
                                target_user_id=int(sel_u["id"]),
                                role=edit_role,
                                is_active=edit_active,
                                db_path=AUTH_DB_PATH,
                            )
                            st.success(f"Updated `{sel_u['username']}`.")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

                    with st.form("reset_pw_form"):
                        reset_pw = st.text_input("New Password (min 8 chars)", type="password")
                        reset_btn = st.form_submit_button("Reset Password")
                    if reset_btn:
                        try:
                            admin_reset_password(auth_token, int(sel_u["id"]), reset_pw, db_path=AUTH_DB_PATH)
                            st.success(f"Password reset for `{sel_u['username']}` (existing sessions revoked).")
                        except Exception as exc:
                            st.error(str(exc))

    with tab_audit:
        try:
            logs = get_audit_logs(auth_token, limit=300, db_path=AUTH_DB_PATH)
        except PermissionError as exc:
            st.error(str(exc))
            return

        logs_df = pd.DataFrame(logs)
        if logs_df.empty:
            st.info("No audit events recorded yet.")
        else:
            status_filter = st.multiselect(
                "Filter by Status",
                options=["SUCCESS", "DENIED", "FAILED"],
                default=["SUCCESS", "DENIED", "FAILED"],
            )
            filtered = logs_df[logs_df["status"].isin(status_filter)] if status_filter else logs_df
            st.dataframe(filtered, width="stretch", hide_index=True, height=360)
            st.download_button(
                "Download Audit Logs (CSV)",
                data=filtered.to_csv(index=False).encode("utf-8"),
                file_name="iomt_security_audit_logs.csv",
                mime="text/csv",
            )
