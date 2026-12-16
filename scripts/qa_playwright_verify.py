"""Full Playwright Chromium QA verification across desktop, tablet, and mobile viewports."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

from playwright.sync_api import sync_playwright

PUBLIC_URL = os.environ.get("QA_TARGET_URL", "http://localhost:8501")
OUT_DIR = Path(__file__).resolve().parent.parent / "documentation" / "screenshots"


def _wait_streamlit_ready(page, expect_chart: bool = False, timeout_ms: int = 30000) -> None:
    page.wait_for_selector('[data-testid="stSidebar"]', timeout=timeout_ms)
    page.wait_for_timeout(1000)
    try:
        page.wait_for_selector('[data-testid="stStatusWidget"]', state="detached", timeout=20000)
    except Exception:
        pass
    try:
        page.wait_for_selector('[data-testid="stSkeleton"]', state="detached", timeout=12000)
    except Exception:
        pass
    if expect_chart:
        try:
            page.wait_for_selector("svg.main-svg", timeout=15000)
        except Exception:
            pass
    page.wait_for_timeout(1200)


def _select_sidebar_page(page, label: str, expect_chart: bool = False) -> None:
    radio_lbl = page.locator('[data-testid="stSidebar"] label', has_text=label).first
    radio_lbl.click()
    _wait_streamlit_ready(page, expect_chart=expect_chart)


def run_qa() -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results: Dict[str, Any] = {
        "url": PUBLIC_URL,
        "http_status": None,
        "websocket_urls": [],
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
        "pages": {},
        "responsive_checks": {},
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on("websocket", lambda ws: results["websocket_urls"].append(ws.url))
        page.on("console", lambda msg: results["console_errors"].append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: results["page_errors"].append(str(err)))
        page.on("requestfailed", lambda req: results["failed_requests"].append(f"{req.url}: {req.failure}"))

        resp = page.goto(PUBLIC_URL, wait_until="domcontentloaded", timeout=45000)
        results["http_status"] = resp.status if resp else None
        page.wait_for_timeout(2000)
        try:
            page.wait_for_selector('[data-testid="stStatusWidget"]', state="detached", timeout=20000)
        except Exception:
            pass

        # 0. Authentication (Initial Admin Setup or Sign In)
        body_0 = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "00_login_screen.png"), full_page=True)
        if "Initial Administrator Setup" in body_0:
            pw_inputs = page.locator('input[type="password"]')
            pw_inputs.nth(0).fill("QaAdmin!2026")
            pw_inputs.nth(1).fill("QaAdmin!2026")
            page.get_by_role("button", name="Create Administrator Account").click()
            _wait_streamlit_ready(page, expect_chart=True, timeout_ms=45000)
        elif "Sign In" in body_0:
            page.get_by_role("textbox", name="Username").fill("admin")
            page.get_by_role("textbox", name="Password").fill("QaAdmin!2026")
            page.get_by_role("button", name="Sign In").click()
            _wait_streamlit_ready(page, expect_chart=True, timeout_ms=45000)
        else:
            _wait_streamlit_ready(page, expect_chart=True, timeout_ms=45000)

        results["pages"]["Authentication"] = {
            "login_screen_captured": True,
            "sidebar_visible_after_login": page.locator('[data-testid="stSidebar"]').count() > 0,
            "screenshot": "documentation/screenshots/00_login_screen.png",
        }

        # 1. Security Overview (wait for both charts to render)
        page.screenshot(path=str(OUT_DIR / "01_security_overview.png"), full_page=True)
        text_1 = page.inner_text("body")
        results["pages"]["Security Overview"] = {
            "has_35530": "35,530" in text_1,
            "has_all_5_cats": all(c in text_1 for c in ["Recon", "DoS", "DDoS", "MQTT", "Spoofing"]),
            "plotly_svgs": page.locator("svg.main-svg").count(),
            "horizontal_overflow": page.evaluate("document.documentElement.scrollWidth > window.innerWidth"),
            "screenshot": "documentation/screenshots/01_security_overview.png",
        }

        # 2. Dataset Management
        _select_sidebar_page(page, "Dataset Management")
        page.screenshot(path=str(OUT_DIR / "02_dataset_management.png"), full_page=True)
        text_2 = page.inner_text("body")
        results["pages"]["Dataset Management"] = {
            "has_loaded_rows": "35,530" in text_2,
            "has_features_79": "79" in text_2,
            "screenshot": "documentation/screenshots/02_dataset_management.png",
        }

        # 3. Data Preprocessing (execute pipeline & capture results)
        _select_sidebar_page(page, "Data Preprocessing")
        page.get_by_role("button", name="Run Leakage-Free Preprocessing Pipeline").click()
        _wait_streamlit_ready(page, timeout_ms=45000)
        text_3 = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "03_data_preprocessing_executed.png"), full_page=True)
        results["pages"]["Data Preprocessing"] = {
            "executed": "persisted" in text_3.lower() or "24,859" in text_3,
            "has_split_counts": "24,859" in text_3 and "5,327" in text_3,
            "screenshot": "documentation/screenshots/03_data_preprocessing_executed.png",
        }

        # 4. Model Training & Eval (Binary + Multiclass screens)
        _select_sidebar_page(page, "Model Training & Eval", expect_chart=True)
        text_4a = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "04a_model_eval_binary.png"), full_page=True)
        page.get_by_role("tab", name="Multiclass Classification (Attack Categories)").click()
        _wait_streamlit_ready(page, expect_chart=True)
        text_4b = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "04b_model_eval_multiclass.png"), full_page=True)
        results["pages"]["Model Training & Eval"] = {
            "binary_best_xgboost": "XGBoost" in text_4a,
            "multiclass_tab_ok": "0.9357" in text_4b or "XGBoost" in text_4b,
            "plotly_svgs": page.locator("svg.main-svg").count(),
            "screenshots": [
                "documentation/screenshots/04a_model_eval_binary.png",
                "documentation/screenshots/04b_model_eval_multiclass.png",
            ],
        }

        # 5. Threat Prediction & Risk (Batch + Single-Record)
        _select_sidebar_page(page, "Threat Prediction & Risk")
        page.get_by_role("button", name="Run Demo Batch (200 flows from active dataset)").click()
        _wait_streamlit_ready(page, expect_chart=True)
        text_5a = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "05a_threat_prediction_batch.png"), full_page=True)

        page.get_by_role("tab", name="Single-Record Interactive Prediction").click()
        page.wait_for_timeout(600)
        page.get_by_role("button", name="Predict & Assess Risk").click()
        _wait_streamlit_ready(page)
        text_5b = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "05b_threat_prediction_single.png"), full_page=True)
        results["pages"]["Threat Prediction & Risk"] = {
            "batch_success": "Predicted 200 records" in text_5a,
            "single_record_result": "Risk Score" in text_5b,
            "screenshots": [
                "documentation/screenshots/05a_threat_prediction_batch.png",
                "documentation/screenshots/05b_threat_prediction_single.png",
            ],
        }

        # 6. Explainable AI (SHAP)
        _select_sidebar_page(page, "Explainable AI (SHAP)", expect_chart=True)
        page.get_by_role("button", name="Explain Selected Record").click()
        _wait_streamlit_ready(page, expect_chart=True)
        text_6 = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "06_explainable_ai_shap.png"), full_page=True)
        results["pages"]["Explainable AI (SHAP)"] = {
            "has_global_importance": "Global Feature Importance" in text_6,
            "has_local_narrative": "Primary threat-driving features" in text_6 or "baseline" in text_6,
            "plotly_svgs": page.locator("svg.main-svg").count(),
            "screenshot": "documentation/screenshots/06_explainable_ai_shap.png",
        }

        # 7. Security Reports
        _select_sidebar_page(page, "Security Reports")
        page.get_by_role("button", name="Generate CSV Assessment Report").click()
        _wait_streamlit_ready(page)
        page.get_by_role("button", name="Generate PDF Security Report").click()
        _wait_streamlit_ready(page)
        text_7 = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "07_security_reports.png"), full_page=True)
        results["pages"]["Security Reports"] = {
            "pdf_generated": "PDF report saved" in text_7,
            "download_buttons": page.locator('[data-testid="stDownloadButton"]').count(),
            "screenshot": "documentation/screenshots/07_security_reports.png",
        }

        # 7b. Recorded Dataset Replay Simulation
        _select_sidebar_page(page, "Dataset Replay")
        page.get_by_role("button", name="▶ Start").click()
        page.wait_for_timeout(2800)
        page.get_by_role("button", name="⏸ Pause").click()
        _wait_streamlit_ready(page, expect_chart=True)
        text_replay = page.inner_text("body")
        page.screenshot(path=str(OUT_DIR / "10_dataset_replay.png"), full_page=True)
        results["pages"]["Dataset Replay"] = {
            "has_replay_banner": "No Live Medical Device Connection" in text_replay,
            "replayed_flows_recorded": "Live Prediction History" in text_replay,
            "plotly_svgs": page.locator("svg.main-svg").count(),
            "screenshot": "documentation/screenshots/10_dataset_replay.png",
        }

        # 7c. User Management & Audit Logs (Admin)
        _select_sidebar_page(page, "User Management & Audit")
        text_um = page.inner_text("body")
        if "analyst_qa" not in text_um:
            page.locator('input[aria-label="Username"]').first.fill("analyst_qa")
            page.locator('input[aria-label="Full Name"]').first.fill("QA Security Analyst")
            page.locator('input[aria-label="Initial Password (min 8 chars)"]').first.fill("AnalystPass!2026")
            page.get_by_role("button", name="Create Account").click()
            _wait_streamlit_ready(page)
        page.screenshot(path=str(OUT_DIR / "11_user_management_audit.png"), full_page=True)
        text_um_after = page.inner_text("body")
        results["pages"]["User Management & Audit"] = {
            "analyst_present": "analyst_qa" in text_um_after,
            "screenshot": "documentation/screenshots/11_user_management_audit.png",
        }

        # 7d. Verify Security Analyst RBAC (Sign Out -> Sign In as Analyst)
        page.get_by_role("button", name="Sign Out").click()
        page.wait_for_timeout(1500)
        page.get_by_role("textbox", name="Username").fill("analyst_qa")
        page.get_by_role("textbox", name="Password").fill("AnalystPass!2026")
        page.get_by_role("button", name="Sign In").click()
        _wait_streamlit_ready(page, expect_chart=True, timeout_ms=45000)
        sidebar_text_analyst = page.locator('[data-testid="stSidebar"]').inner_text()
        results["pages"]["Analyst RBAC Check"] = {
            "has_replay": "Dataset Replay" in sidebar_text_analyst,
            "has_reports": "Security Reports" in sidebar_text_analyst,
            "admin_pages_hidden": all(
                x not in sidebar_text_analyst
                for x in ["Dataset Management", "Data Preprocessing", "User Management & Audit"]
            ),
        }

        # 8. Tablet (768x1024) & Mobile (390x844) Responsive Checks
        _select_sidebar_page(page, "Security Overview", expect_chart=True)
        for name, w, h, fname in [
            ("tablet", 768, 1024, "08_tablet_responsive.png"),
            ("mobile", 390, 844, "09_mobile_responsive.png"),
        ]:
            page.set_viewport_size({"width": w, "height": h})
            _wait_streamlit_ready(page, expect_chart=True)
            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            page.screenshot(path=str(OUT_DIR / fname), full_page=True)
            results["responsive_checks"][name] = {
                "viewport": f"{w}x{h}",
                "horizontal_overflow": overflow,
                "screenshot": f"documentation/screenshots/{fname}",
            }

        browser.close()

    (OUT_DIR / "qa_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    print(json.dumps(run_qa(), indent=2))
