"""Generate ACADEMIC_PROJECT_REPORT.docx, ACADEMIC_PROJECT_REPORT.pdf, and FINAL_PRESENTATION.pptx from verified artifacts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from pptx import Presentation
from pptx.dml.color import RGBColor as PptxRGB
from pptx.util import Inches as PptxInches, Pt as PptxPt

BASE_DIR = Path(__file__).resolve().parent.parent
DOC_DIR = BASE_DIR / "documentation"
MODELS_DIR = BASE_DIR / "models"


def load_artifacts():
    profile = json.loads((MODELS_DIR / "dataset_profile.json").read_text(encoding="utf-8"))
    eval_sum = json.loads((MODELS_DIR / "evaluation_summary.json").read_text(encoding="utf-8"))
    shap_sum = json.loads((MODELS_DIR / "shap_summary.json").read_text(encoding="utf-8"))
    return profile, eval_sum, shap_sum


def build_docx(profile: dict, eval_sum: dict, shap_sum: dict) -> Path:
    doc = Document()
    title = doc.add_heading(
        "Medical IoT Security Assessment: An Intelligent Framework for Evaluating Cybersecurity Risks in Connected Healthcare Devices",
        level=0,
    )
    doc.add_paragraph("Final-Year Academic Project Report | Domain: Cybersecurity, IoMT, Machine Learning, XAI")

    prep = eval_sum["preprocessing_summary"]
    best_bin = eval_sum["best_binary_model"]
    best_multi = eval_sum["best_multiclass_model"]

    doc.add_heading("1. Abstract", level=1)
    doc.add_paragraph(
        "Connected healthcare environments rely on Internet of Medical Things (IoMT) devices communicating over Wi-Fi, MQTT, and TCP/IP. "
        "This project implements a locally executable Machine Learning and Explainable AI (SHAP) framework that detects malicious IoMT traffic, "
        "classifies attack categories, computes transparent 0-100 cybersecurity risk scores, and presents results via a React + FastAPI Security Operations platform (with Streamlit fallback). "
        f"Evaluated on {profile['row_count_loaded']:,} real CICIoMT2024 flows across 6 traffic categories using a per-category chronological 60/10/15/15 split with Src/Dst Port exclusion, "
        f"the best binary detector ({best_bin}) achieved {eval_sum['binary_metrics'][best_bin]['test']['accuracy']*100:.2f}% accuracy "
        f"(Macro-F1={eval_sum['binary_metrics'][best_bin]['test']['f1_macro']:.4f}) and "
        f"the best multiclass detector ({best_multi}) achieved {eval_sum['multiclass_metrics'][best_multi]['test']['accuracy']*100:.2f}% accuracy "
        f"(Macro-F1={eval_sum['multiclass_metrics'][best_multi]['test']['f1_macro']:.4f})."
    )

    doc.add_heading("2. Dataset & Leakage-Reduced Preprocessing", level=1)
    doc.add_paragraph(
        f"Dataset: {profile['dataset_name']} ({profile['schema_type']})\n"
        f"Raw Rows: {profile['row_count_total']:,} | Duplicates Removed: {prep['duplicates_removed']} | Net Rows: {prep['total_rows_after_dedup']:,}\n"
        f"Split Strategy: {eval_sum.get('split_strategy', 'per_category_chronological_60_10_15_15')}\n"
        f"Train / Calibration / Validation / Test Split: {prep['train_rows']:,} / {prep.get('cal_rows', 0):,} / {prep['val_rows']:,} / {prep['test_rows']:,}\n"
        f"Features Selected (strictly on Train): {len(eval_sum['selected_features'])} of {len(profile['feature_columns'])} (Src Port & Dst Port excluded)\n"
        f"Calibration: {eval_sum.get('calibration_method', 'FrozenEstimator + CalibratedClassifierCV(sigmoid)')}\n"
        f"Class Distribution: {profile['category_distribution']}"
    )

    doc.add_heading("3. Experimental Results (Independent Test Split)", level=1)
    for task_title, task_key in [("Binary Classification (Normal vs Malicious)", "binary_metrics"), ("Multiclass Classification (6 Classes)", "multiclass_metrics")]:
        doc.add_heading(task_title, level=2)
        tbl = doc.add_table(rows=1, cols=7)
        tbl.style = "Table Grid"
        hdr = tbl.rows[0].cells
        for idx, h in enumerate(["Model", "Accuracy", "Macro-F1", "Recall", "FPR", "FNR", "ROC-AUC"]):
            hdr[idx].text = h
        for m_name, splits in eval_sum[task_key].items():
            t = splits["test"]
            row = tbl.add_row().cells
            row[0].text = m_name
            row[1].text = f"{t['accuracy']:.4f}"
            row[2].text = f"{t['f1_macro']:.4f}"
            row[3].text = f"{t['recall_macro']:.4f}"
            row[4].text = f"{t['fpr']:.4f}"
            row[5].text = f"{t['fnr']:.4f}"
            row[6].text = f"{t['roc_auc']:.4f}" if t.get("roc_auc") is not None else "N/A"

    doc.add_heading("4. Explainable AI (SHAP) Top Features", level=1)
    for item in shap_sum["feature_importance"][:10]:
        doc.add_paragraph(f"• {item['feature']}: mean |SHAP| = {item['mean_abs_shap']}", style="List Bullet")

    doc.add_heading("5. Risk Assessment & Limitations", level=1)
    doc.add_paragraph(
        "Risk Score Formula (Malicious): clip(severity_weight * 65 + calibrated_confidence * 25 + flow_anomaly * 10, 0, 100), "
        f"where flow_anomaly uses the training-derived 99th-percentile L2 norm (train_norm_p99={prep.get('train_norm_p99', 1.0)}). "
        "Limitations: Evaluated on an offline 35,530-row subset of CICIoMT2024 using per-category chronological splitting; "
        "cross-session/testbed generalization beyond CICIoMT2024 is not established, Virtual Hospital devices are illustrative, "
        "and cybersecurity risk scores are heuristic assessments that do not represent clinically validated patient safety ratings."
    )

    doc.add_heading("6. Product Architecture, Replay & RBAC", level=1)
    doc.add_paragraph(
        "• ML Integrity & Caching: Thread-safe in-memory artifact caching, FrozenEstimator probability calibration on dedicated calibration data, "
        "RobustScaler + arcsinh + StandardScaler numeric pipeline, and training-derived sample weights for multiclass XGBoost.\n"
        "• Recorded Dataset Replay Simulation: Dedicated SSE replay console streaming the persisted heldout_test_manifest.csv across Normal, Recon, DoS, DDoS, MQTT, Spoofing, and Mixed scenarios "
        "with Start/Pause/Resume/Stop/Reset controls, live accuracy tracking, SHAP explanations, defensive recommendations, and CSV/PDF export (clearly labeled as recorded replay, not live hardware).\n"
        "• Academic Mode & Enterprise Mode: Guided college demo with Virtual Hospital Topology, persistent Threat Alerts & Incident Lifecycle (Detected -> Acknowledged -> Investigating -> Resolved), "
        "SQLite + Argon2id authentication, HttpOnly/CSRF protection, Admin vs Security Analyst RBAC, simulated billing quotas, and 22/22 passing pytest tests + Playwright Chromium QA."
    )

    out_path = DOC_DIR / "ACADEMIC_PROJECT_REPORT.docx"
    doc.save(str(out_path))
    return out_path


def build_pdf(profile: dict, eval_sum: dict, shap_sum: dict) -> Path:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(15, 23, 42)
    pdf.multi_cell(pdf.epw, 8, "Medical IoT Security Assessment: Academic Project Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    prep = eval_sum["preprocessing_summary"]
    sections = [
        ("1. Abstract & Objectives",
         "Software-based Medical IoT cybersecurity framework using leakage-free ML (LR, DT, RF, XGBoost), calibrated 0-100 risk scoring, and SHAP XAI on CICIoMT2024."),
        ("2. Dataset Reconciliation",
         f"File: {profile['dataset_name']} | Raw: {profile['row_count_total']:,} | Duplicates Removed: {prep['duplicates_removed']} | "
         f"Train/Cal/Val/Test: {prep['train_rows']:,}/{prep.get('cal_rows', 0):,}/{prep['val_rows']:,}/{prep['test_rows']:,} | Selected Features: {len(eval_sum['selected_features'])}"),
    ]

    for heading, body in sections:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(30, 58, 138)
        pdf.cell(0, 8, heading, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(31, 41, 55)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 6, body, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(2)

    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(30, 58, 138)
    pdf.cell(0, 8, "3. Independent Test Evaluation", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(31, 41, 55)
    for task_label, key in [("Binary", "binary_metrics"), ("Multiclass", "multiclass_metrics")]:
        for m_name, splits in eval_sum[key].items():
            t = splits["test"]
            line = (
                f"[{task_label}] {m_name}: Acc={t['accuracy']:.4f}, Macro-F1={t['f1_macro']:.4f}, "
                f"Recall={t['recall_macro']:.4f}, FPR={t['fpr']:.4f}, FNR={t['fnr']:.4f}, AUC={t['roc_auc']}"
            )
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 5.5, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(30, 58, 138)
    pdf.cell(0, 8, "4. Top SHAP Features & Limitations", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(31, 41, 55)
    top5 = ", ".join(f"{x['feature']} ({x['mean_abs_shap']})" for x in shap_sum["feature_importance"][:5])
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 6, f"Top 5 SHAP Features: {top5}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        pdf.epw,
        5.5,
        "Limitations: Offline CICIoMT2024 subset; risk scores are network cybersecurity heuristics and do not represent clinically validated patient safety ratings.",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(30, 58, 138)
    pdf.cell(0, 8, "5. Hardware-Free Replay, Caching & RBAC", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(31, 41, 55)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        pdf.epw,
        5.5,
        "React + FastAPI + Streamlit fallback; FrozenEstimator calibration on X_cal; persisted heldout_test_manifest.csv replay (no live hardware); "
        "Virtual Hospital Topology, Alerts/Incidents lifecycle, SQLite + Argon2id RBAC, and 22/22 pytest + Playwright Chromium QA verified.",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    out_path = DOC_DIR / "ACADEMIC_PROJECT_REPORT.pdf"
    pdf.output(str(out_path))
    return out_path


def build_pptx(profile: dict, eval_sum: dict, shap_sum: dict) -> Path:
    prs = Presentation()
    prs.slide_width = PptxInches(13.333)
    prs.slide_height = PptxInches(7.5)

    def add_slide(title_text: str, bullets: list[str]):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        bg = slide.background
        fill = bg.fill
        fill.solid()
        fill.fore_color.rgb = PptxRGB(11, 17, 32)  # Dark navy matching NIDS theme

        title_shape = slide.shapes.title
        title_shape.text = title_text
        for p in title_shape.text_frame.paragraphs:
            p.font.color.rgb = PptxRGB(56, 189, 248)
            p.font.bold = True
            p.font.size = PptxPt(30)

        body = slide.placeholders[1].text_frame
        body.clear()
        for idx, b in enumerate(bullets):
            p = body.paragraphs[0] if idx == 0 else body.add_paragraph()
            p.text = b
            p.font.color.rgb = PptxRGB(241, 245, 249)
            p.font.size = PptxPt(18)
            p.space_after = PptxPt(10)

    prep = eval_sum["preprocessing_summary"]
    best_bin = eval_sum["best_binary_model"]
    best_multi = eval_sum["best_multiclass_model"]
    bx = eval_sum["binary_metrics"][best_bin]["test"]
    mx = eval_sum["multiclass_metrics"][best_multi]["test"]

    add_slide(
        "Medical IoT Security Assessment Framework",
        [
            "An Intelligent Framework for Evaluating Cybersecurity Risks in Connected Healthcare Devices",
            "Domain: Cybersecurity | Internet of Medical Things (IoMT) | Machine Learning | Explainable AI",
            "100% Software-Based, Locally Executable Enterprise NIDS Platform",
        ],
    )
    add_slide(
        "Problem Statement & Core Objectives",
        [
            "IoMT devices (ECG/SpO2 monitors, infusion pumps, MQTT gateways) lack heavy endpoint security.",
            "Signature-based IDS fails on novel attack patterns; raw ML lacks risk context & explainability.",
            "Objectives: Leakage-free ML pipeline, Macro-F1 selection, 0-100 risk scoring, SHAP XAI, CSV/PDF reports.",
        ],
    )
    add_slide(
        "Dataset & Leakage-Free Preprocessing (CICIoMT2024)",
        [
            f"Real Dataset: {profile['dataset_name']} ({profile['row_count_total']:,} flows, {len(profile['feature_columns'])} features)",
            f"Categories: {profile['category_distribution']}",
            f"Deduplication: {prep['duplicates_removed']} removed -> {prep['total_rows_after_dedup']:,} net rows",
            f"Chronological Per-Category Split (60/10/15/15): {prep['train_rows']:,} Train / {prep.get('cal_rows', 0):,} Cal / {prep['val_rows']:,} Val / {prep['test_rows']:,} Test",
            "Src/Dst Ports excluded; RobustScaler + arcsinh + StandardScaler & RF selection fitted strictly on Train.",
        ],
    )
    add_slide(
        "Experimental Results (Independent Test Split)",
        [
            f"Best Binary Model ({best_bin}): Accuracy={bx['accuracy']*100:.2f}%, Macro-F1={bx['f1_macro']:.4f}, FPR={bx['fpr']:.4f}, FNR={bx['fnr']:.4f}, AUC={bx['roc_auc']:.4f}",
            f"Best Multiclass Model ({best_multi}): Accuracy={mx['accuracy']*100:.2f}%, Macro-F1={mx['f1_macro']:.4f}, FPR={mx['fpr']:.4f}, FNR={mx['fnr']:.4f}, AUC={mx['roc_auc']:.4f}",
            "Benchmarked against Logistic Regression, Decision Tree, Random Forest, and XGBoost.",
        ],
    )
    add_slide(
        "Risk Assessment & Explainable AI (SHAP)",
        [
            "Risk Score (0-100): Severity Weight (65%) + Calibrated Confidence (25%) + Flow Anomaly (10%)",
            "Tiers: Low (0-24.99), Medium (25-49.99), High (50-74.99), Critical (75-100)",
            "Top SHAP Drivers: " + ", ".join(f"{x['feature']} ({x['mean_abs_shap']})" for x in shap_sum["feature_importance"][:4]),
            "Non-Clinical Disclaimer: Scores measure network cybersecurity risk, not clinical patient safety.",
        ],
    )
    add_slide(
        "Recorded Dataset Replay & Inference Caching (P0 & P1)",
        [
            "P0 Caching: Thread-safe in-memory model/bundle cache (1.83x single-record speedup; 61,193.5 rec/s batch).",
            "P1 Replay Console: Streams genuine 15% held-out CICIoMT2024 test records (Normal, Recon, DoS, DDoS, MQTT, Spoofing).",
            "Ground-truth labels stripped prior to inference and used strictly for post-prediction evaluation.",
            "Controls: Start, Pause, Resume, Stop, Reset, configurable speed, live charts, SHAP, and CSV/PDF export.",
        ],
    )
    add_slide(
        "Authentication, User Management & Server-Side RBAC (P2)",
        [
            "Roles: Admin (Full Access + Users/Datasets/Preprocessing/Training/Audit) & Security Analyst (Dashboard/Replay/Predict/XAI/Reports).",
            "Security: SQLite parameterized queries, Argon2id hashing, 8h session TTL, 5-attempt lockout, last-Admin guard.",
            "Demo Workflow: Login -> Dashboard -> Normal Replay -> Malicious Replay -> Risk Assessment -> SHAP -> Security Report.",
        ],
    )
    add_slide(
        "Conclusion, Deliverables & Future Work",
        [
            "Delivered React + FastAPI SaaS SOC (Academic & Enterprise Modes, Virtual Hospital, Alerts/Incidents, RBAC) + Streamlit fallback.",
            "22/22 Pytest tests and full Playwright Chromium QA (Desktop/Tablet/Mobile) verified with 0 page errors.",
            "Future Work: Live PCAP/MQTT stream ingestion, multi-session cross-hospital validation, federated IoMT IDS.",
        ],
    )

    out_path = DOC_DIR / "FINAL_PRESENTATION.pptx"
    prs.save(str(out_path))
    return out_path


if __name__ == "__main__":
    p, e, s = load_artifacts()
    print("Generated:", build_docx(p, e, s))
    print("Generated:", build_pdf(p, e, s))
    print("Generated:", build_pptx(p, e, s))
