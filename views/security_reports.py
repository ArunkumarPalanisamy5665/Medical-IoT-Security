"""Module 9: Security Assessment Reports (CSV & PDF Export)."""

from __future__ import annotations

import streamlit as st

from config.settings import REPORTS_DIR
from src.report_generator import build_summary_dataframe, export_csv_report, export_pdf_report


def render_security_reports(
    dataset_profile: dict | None,
    eval_summary: dict | None,
    shap_summary: dict | None,
) -> None:
    st.markdown("## Security Assessment Reports")
    st.caption("Generate and download verified CSV metrics and formatted PDF cybersecurity assessment reports.")

    if not dataset_profile or not eval_summary:
        st.info("Load a dataset and complete model training before generating reports.")
        return

    st.markdown("#### Preview: Model Evaluation Summary")
    st.dataframe(build_summary_dataframe(eval_summary, "binary_metrics"), width='stretch', hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Generate CSV Assessment Report", type="primary"):
            csv_path = export_csv_report(
                eval_summary=eval_summary,
                predictions_df=None,
                output_dir=REPORTS_DIR,
            )
            st.session_state["generated_csv_path"] = str(csv_path)
            st.success(f"CSV report saved to `{csv_path.name}`.")

        if st.session_state.get("generated_csv_path"):
            with open(st.session_state["generated_csv_path"], "rb") as f:
                st.download_button(
                    "Download CSV Report",
                    data=f.read(),
                    file_name="iomt_security_assessment.csv",
                    mime="text/csv",
                )

    with c2:
        if st.button("Generate PDF Security Report", type="primary"):
            pdf_path = export_pdf_report(
                dataset_profile=dataset_profile,
                eval_summary=eval_summary,
                shap_summary=shap_summary,
                output_dir=REPORTS_DIR,
            )
            st.session_state["generated_pdf_path"] = str(pdf_path)
            st.success(f"PDF report saved to `{pdf_path.name}`.")

        if st.session_state.get("generated_pdf_path"):
            with open(st.session_state["generated_pdf_path"], "rb") as f:
                st.download_button(
                    "Download PDF Report",
                    data=f.read(),
                    file_name="iomt_security_assessment_report.pdf",
                    mime="application/pdf",
                )
