"""Security Assessment Report Generator (CSV and formatted PDF export)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from config.settings import REPORTS_DIR


def build_summary_dataframe(
    eval_summary: Dict[str, Any],
    task_key: str = "binary_metrics",
) -> pd.DataFrame:
    """Flatten model evaluation metrics into a clean tabular DataFrame for CSV/UI export."""
    metrics_map = eval_summary.get(task_key, {})
    rows = []
    for model_name, splits in metrics_map.items():
        test_m = splits.get("test", {})
        val_m = splits.get("validation", {})
        rows.append(
            {
                "Model": model_name,
                "Val_Macro_F1": val_m.get("f1_macro"),
                "Test_Accuracy": test_m.get("accuracy"),
                "Test_Precision_Macro": test_m.get("precision_macro"),
                "Test_Recall_Macro": test_m.get("recall_macro"),
                "Test_F1_Macro": test_m.get("f1_macro"),
                "Test_F1_Weighted": test_m.get("f1_weighted"),
                "Test_FPR": test_m.get("fpr"),
                "Test_FNR": test_m.get("fnr"),
                "Test_ROC_AUC": test_m.get("roc_auc"),
                "Train_Time_Sec": test_m.get("train_time_sec"),
                "Predict_Time_Sec": test_m.get("predict_time_sec"),
            }
        )
    return pd.DataFrame(rows)


def sanitize_csv_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Prevent spreadsheet formula injection by prefixing risky leading characters with an apostrophe."""
    safe_df = df.copy()
    risky_prefixes = ("=", "+", "-", "@", "\t", "\r")
    for col in safe_df.columns:
        if pd.api.types.is_object_dtype(safe_df[col]) or pd.api.types.is_string_dtype(safe_df[col]):
            safe_df[col] = safe_df[col].map(
                lambda v: f"'{v}" if isinstance(v, str) and v.startswith(risky_prefixes) else v
            )
    return safe_df


def export_csv_report(
    eval_summary: Dict[str, Any],
    predictions_df: Optional[pd.DataFrame] = None,
    output_dir: Path = REPORTS_DIR,
) -> Path:
    """Export model evaluation comparison and optional prediction results to CSV."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if predictions_df is not None and not predictions_df.empty:
        out_path = output_dir / f"iomt_threat_predictions_{ts}.csv"
        sanitize_csv_dataframe(predictions_df).to_csv(out_path, index=False)
        return out_path

    df_bin = build_summary_dataframe(eval_summary, "binary_metrics")
    df_bin.insert(0, "Task", "Binary")
    df_multi = build_summary_dataframe(eval_summary, "multiclass_metrics")
    df_multi.insert(0, "Task", "Multiclass")
    combined = pd.concat([df_bin, df_multi], ignore_index=True)
    out_path = output_dir / f"iomt_security_assessment_{ts}.csv"
    sanitize_csv_dataframe(combined).to_csv(out_path, index=False)
    return out_path


class _SecurityPDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(30, 64, 175)
        self.cell(
            0,
            8,
            "Medical IoT Security Assessment Report",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
            align="L",
        )
        self.set_draw_color(200, 210, 225)
        self.line(10, 18, 200, 18)
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def _safe_text(text: str) -> str:
    return str(text).encode("latin-1", errors="replace").decode("latin-1")


def _write_line(pdf: FPDF, text: str, h: float = 6.0) -> None:
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, h, _safe_text(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def export_pdf_report(
    dataset_profile: Dict[str, Any],
    eval_summary: Dict[str, Any],
    shap_summary: Optional[Dict[str, Any]] = None,
    recommendations: Optional[List[str]] = None,
    output_dir: Path = REPORTS_DIR,
) -> Path:
    """Generate a structured, academic & executive PDF security assessment report."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = output_dir / f"iomt_security_report_{ts}.pdf"

    pdf = _SecurityPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 10, "Medical IoT Cybersecurity Assessment Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(75, 85, 99)
    pdf.cell(0, 6, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)

    # 1. Dataset Information
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(30, 58, 138)
    pdf.cell(0, 8, "1. Dataset & Preprocessing Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(31, 41, 55)

    prep = eval_summary.get("preprocessing_summary", {})
    lines = [
        f"Dataset File: {dataset_profile.get('dataset_name', 'N/A')} ({dataset_profile.get('schema_type', 'N/A')})",
        f"Total Rows Loaded: {dataset_profile.get('row_count_loaded', 'N/A')} (Original: {dataset_profile.get('row_count_total', 'N/A')})",
        f"Train / Val / Test Split: {prep.get('train_rows', 0)} / {prep.get('val_rows', 0)} / {prep.get('test_rows', 0)}",
        f"Selected Features: {len(eval_summary.get('selected_features', []))}",
        f"Duplicates Removed: {prep.get('duplicates_removed', 0)} | Imbalance Ratio: {dataset_profile.get('imbalance_ratio', 'N/A')}",
        f"Attack Distribution: {dataset_profile.get('category_distribution', {})}",
    ]
    for line in lines:
        _write_line(pdf, line, 6)
    pdf.ln(3)

    # 2. Model Comparison
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(30, 58, 138)
    pdf.cell(0, 8, "2. Independent Test Evaluation (Binary & Multiclass)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(31, 41, 55)

    _write_line(
        pdf,
        f"Best Binary Model (by Val Macro-F1): {eval_summary.get('best_binary_model', 'N/A')} | "
        f"Best Multiclass Model: {eval_summary.get('best_multiclass_model', 'N/A')}",
        6,
    )
    pdf.ln(2)

    df_bin = build_summary_dataframe(eval_summary, "binary_metrics")
    for _, row in df_bin.iterrows():
        line = (
            f"[Binary] {row['Model']}: Acc={row['Test_Accuracy']}, "
            f"Macro-F1={row['Test_F1_Macro']}, Recall={row['Test_Recall_Macro']}, "
            f"FPR={row['Test_FPR']}, FNR={row['Test_FNR']}, AUC={row['Test_ROC_AUC']}"
        )
        _write_line(pdf, line, 5.5)
    pdf.ln(2)

    df_multi = build_summary_dataframe(eval_summary, "multiclass_metrics")
    for _, row in df_multi.iterrows():
        line = (
            f"[Multiclass] {row['Model']}: Acc={row['Test_Accuracy']}, "
            f"Macro-F1={row['Test_F1_Macro']}, Recall={row['Test_Recall_Macro']}, "
            f"FPR={row['Test_FPR']}, FNR={row['Test_FNR']}"
        )
        _write_line(pdf, line, 5.5)
    pdf.ln(3)

    # 3. Explainable AI Findings
    if shap_summary and shap_summary.get("feature_importance"):
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(30, 58, 138)
        pdf.cell(0, 8, "3. Explainable AI (SHAP Global Feature Importance)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(31, 41, 55)
        for item in shap_summary["feature_importance"][:10]:
            _write_line(pdf, f"- {item['feature']}: mean |SHAP| = {item['mean_abs_shap']}", 6)
        pdf.ln(3)

    # 4. Security Recommendations & Limitations
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(30, 58, 138)
    pdf.cell(0, 8, "4. Security Recommendations & Project Limitations", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(31, 41, 55)

    recs = recommendations or [
        "Segment IoMT devices into isolated VLANs with strict firewall ACLs and mTLS/TLS 1.3.",
        "Enable rate-limiting and Dynamic ARP Inspection (DAI) at healthcare network gateways.",
        "Monitor high-importance flow telemetry features identified by SHAP for drift.",
    ]
    for r in recs:
        _write_line(pdf, f"* {r}", 6)

    pdf.ln(2)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(100, 116, 139)
    _write_line(
        pdf,
        "Limitation Notice: All metrics and risk scores are computed from offline network traffic "
        "datasets. Cybersecurity risk scores do not constitute clinically validated patient safety ratings.",
        5,
    )

    pdf.output(str(out_path))
    return out_path
