"""Comprehensive Playwright E2E & Visual QA for React + FastAPI SaaS (Dark & Light, Desktop/Tablet/Mobile)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("SAAS_QA_URL", "http://127.0.0.1:8000")
OUT_DIR = Path(__file__).resolve().parent.parent / "documentation" / "screenshots_saas"


def run_saas_qa() -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results: Dict[str, Any] = {
        "url": BASE_URL,
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
        "pages": {},
        "responsive_checks": {},
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        page = context.new_page()

        page.on("console", lambda msg: results["console_errors"].append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: results["page_errors"].append(str(err)))
        page.on("requestfailed", lambda req: results["failed_requests"].append(f"{req.url}: {req.failure}"))

        # 1. Public Landing Page (Dark)
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT_DIR / "01_landing_dark.png"), full_page=True)
        results["pages"]["Landing"] = {
            "has_title": "Medical IoT Security Assessment" in page.inner_text("body"),
            "horizontal_overflow": page.evaluate("document.documentElement.scrollWidth > window.innerWidth"),
        }

        # 2. Public Pricing Page
        page.goto(f"{BASE_URL}/pricing", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT_DIR / "02_pricing_dark.png"), full_page=True)
        body_price = page.inner_text("body")
        results["pages"]["Pricing"] = {
            "has_simulated_disclaimer": "Simulated SaaS Billing" in body_price,
            "has_all_plans": all(x in body_price for x in ["Starter", "Pro SOC", "Enterprise"]),
        }

        # 3. Initial Admin Setup / Login
        page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT_DIR / "03_login_setup.png"), full_page=True)
        if "Initial Administrator Setup" in page.inner_text("body"):
            page.locator("#auth-password").fill("QaAdmin!2026")
            page.locator("#auth-confirm").fill("QaAdmin!2026")
            page.get_by_role("button", name="Create Administrator Account").click()
        else:
            page.locator("#auth-username").fill("admin")
            page.locator("#auth-password").fill("QaAdmin!2026")
            page.locator("form").get_by_role("button", name="Sign In").click()

        page.wait_for_url("**/app/overview", timeout=15000)
        page.wait_for_timeout(1200)
        page.screenshot(path=str(OUT_DIR / "04_overview_dark.png"), full_page=True)
        body_ov = page.inner_text("body")
        results["pages"]["Overview"] = {
            "has_35530": "35,530" in body_ov,
            "has_xgboost": "XGBoost" in body_ov,
            "echarts_canvases": page.locator("canvas").count(),
            "horizontal_overflow": page.evaluate("document.documentElement.scrollWidth > window.innerWidth"),
        }

        # 4. SSE Dataset Replay (Start -> wait -> Pause -> SHAP)
        page.get_by_role("link", name="Map & Replay").click()
        page.wait_for_url("**/app/replay")
        page.wait_for_timeout(600)
        page.get_by_role("button", name="Start").click()
        page.wait_for_timeout(2500)
        page.get_by_role("button", name="Pause").click()
        page.wait_for_timeout(600)
        page.get_by_role("button", name="Explain Step with SHAP").click()
        page.wait_for_timeout(1200)
        page.screenshot(path=str(OUT_DIR / "05_replay_sse_dark.png"), full_page=True)
        body_rep = page.inner_text("body")
        results["pages"]["Dataset Replay"] = {
            "has_banner": "No Live Medical Device Connection" in body_rep,
            "has_history": "Live Prediction History" in body_rep,
            "echarts_canvases": page.locator("canvas").count(),
        }

        # 5. Threat Prediction (200-flow Demo)
        page.get_by_role("link", name="Threat Hunt").click()
        page.wait_for_url("**/app/predict")
        page.get_by_role("button", name="Run Held-Out Demo Batch (200 Flows)").click()
        page.wait_for_timeout(1500)
        page.screenshot(path=str(OUT_DIR / "06_predict_dark.png"), full_page=True)
        results["pages"]["Threat Prediction"] = {
            "has_200_flows": "200 total" in page.inner_text("body"),
        }

        # 6. Models & Eval
        page.get_by_role("link", name="Detections & ML").click()
        page.wait_for_url("**/app/models")
        page.wait_for_timeout(900)
        page.screenshot(path=str(OUT_DIR / "07_models_dark.png"), full_page=True)
        results["pages"]["Models & Eval"] = {
            "has_xgboost": "XGBoost" in page.inner_text("body"),
            "echarts_canvases": page.locator("canvas").count(),
        }

        # 7. Explainable AI (SHAP)
        page.get_by_role("link", name="Explainable AI").click()
        page.wait_for_url("**/app/xai")
        page.wait_for_timeout(700)
        page.get_by_role("button", name="Explain Selected Record").click()
        page.wait_for_timeout(1200)
        page.screenshot(path=str(OUT_DIR / "08_xai_dark.png"), full_page=True)
        results["pages"]["Explainable AI"] = {
            "has_global": "Global Feature Importance" in page.inner_text("body"),
            "echarts_canvases": page.locator("canvas").count(),
        }

        # 8. Security Reports (Download PDF)
        page.get_by_role("link", name="Reports").click()
        page.wait_for_url("**/app/reports")
        page.wait_for_timeout(500)
        with page.expect_download() as dl_info:
            page.get_by_role("button", name="Download PDF Security Report").click()
        dl = dl_info.value
        page.screenshot(path=str(OUT_DIR / "09_reports_dark.png"), full_page=True)
        results["pages"]["Security Reports"] = {
            "pdf_downloaded": dl.suggested_filename.endswith(".pdf"),
        }

        # 8b. Academic Mode & 19-Step Demo Workflow
        page.get_by_role("button", name="Academic", exact=True).click()
        page.wait_for_url("**/app/academic")
        page.wait_for_timeout(600)
        page.get_by_role("button", name="Run Recorded Normal Traffic").click()
        page.wait_for_timeout(2000)
        page.get_by_role("button", name="Run Recorded DDoS Attack").click()
        page.wait_for_timeout(2200)
        page.get_by_role("button", name="Explain Latest Replayed Flow").click()
        page.wait_for_selector("text=Top Feature Drivers", timeout=10000)
        page.screenshot(path=str(OUT_DIR / "15_academic_demo.png"), full_page=True)
        acad_text = page.inner_text("body")
        results["pages"]["Academic Mode"] = {
            "normal_replayed": "Replayed 5 Normal Flows" in acad_text,
            "ddos_detected": "Detected" in acad_text and "Malicious Flows" in acad_text,
            "shap_drivers_shown": "Top Feature Drivers" in acad_text,
        }

        # 8c. Virtual Hospital Network
        page.get_by_role("link", name="Virtual Hospital", exact=True).click()
        page.wait_for_url("**/app/hospital")
        page.wait_for_timeout(900)
        page.get_by_role("button", name="ECG Monitor").click()
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT_DIR / "16_virtual_hospital.png"), full_page=True)
        hosp_text = page.inner_text("body")
        results["pages"]["Virtual Hospital"] = {
            "has_virtual_disclaimer": "Virtual / Illustrative Devices Only" in hosp_text,
            "has_7_devices": all(d in hosp_text for d in ["Network Gateway", "ECG Monitor", "Ventilator", "Infusion Pump", "Pulse Oximeter", "Smart Hospital Bed", "Medical Sensor"]),
            "echarts_canvases": page.locator("canvas").count(),
        }

        # Switch back to Enterprise Mode -> Alerts & Incidents Lifecycle
        page.get_by_role("button", name="Enterprise", exact=True).click()
        page.wait_for_url("**/app/overview")
        page.wait_for_timeout(500)
        page.get_by_role("link", name="Alerts & Incidents").click()
        page.wait_for_url("**/app/incidents")
        page.wait_for_timeout(700)
        page.locator("tbody tr").first.click()
        page.wait_for_timeout(300)
        page.get_by_role("button", name="Create Incident").click()
        page.wait_for_timeout(800)
        page.get_by_role("button", name="Update Incident Status").click()
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT_DIR / "17_alerts_incidents.png"), full_page=True)
        inc_text = page.inner_text("body")
        results["pages"]["Alerts & Incidents"] = {
            "incident_created_and_updated": "Investigating" in inc_text,
            "has_admin_disclaimer": "administrative investigation status" in inc_text,
        }

        # 9. Users & Audit Logs (Create Analyst)
        page.get_by_role("link", name="Users & Audit").click()
        page.wait_for_url("**/app/users")
        page.wait_for_timeout(500)
        if "analyst_qa" not in page.inner_text("body"):
            page.get_by_placeholder("Username (3-32 chars)").fill("analyst_qa")
            page.get_by_placeholder("Full Name").fill("QA Security Analyst")
            page.get_by_placeholder("Initial Password (min 8 chars)").fill("AnalystPass!2026")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_timeout(800)
        page.screenshot(path=str(OUT_DIR / "10_users_audit_dark.png"), full_page=True)
        results["pages"]["Users & Audit"] = {
            "analyst_created": "analyst_qa" in page.inner_text("body"),
        }

        # 10. Settings & Slate Light Theme Verification
        page.get_by_role("link", name="Settings & Plan").click()
        page.wait_for_url("**/app/settings")
        page.get_by_role("button", name="Slate Light").click()
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT_DIR / "11_settings_light.png"), full_page=True)
        is_light = page.evaluate("document.documentElement.classList.contains('light')")
        page.get_by_role("link", name="Dashboard").click()
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT_DIR / "12_overview_light.png"), full_page=True)
        results["pages"]["Light Theme"] = {"light_class_applied": is_light}

        # Switch back to Obsidian Dark & test SPA refresh persistence
        page.get_by_role("button", name="Toggle color theme").click()
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(600)
        results["pages"]["SPA Refresh"] = {"stayed_authenticated": "/app/" in page.url}

        # 11. Sign Out & Sign In as Security Analyst (RBAC Check)
        page.get_by_role("button", name="Sign Out").click()
        page.wait_for_url("**/login")
        page.locator("#auth-username").fill("analyst_qa")
        page.locator("#auth-password").fill("AnalystPass!2026")
        page.locator("form").get_by_role("button", name="Sign In").click()
        page.wait_for_url("**/app/overview")
        page.wait_for_timeout(600)
        nav_text = page.locator("aside").first.inner_text()
        results["pages"]["Analyst RBAC"] = {
            "has_replay": "Map & Replay" in nav_text,
            "admin_links_hidden": all(x not in nav_text for x in ["Users & Audit", "Datasets", "Preprocessing"]),
        }

        # 12. Tablet & Mobile Responsive Checks
        for name, w, h, fname in [
            ("tablet", 768, 1024, "13_tablet_responsive.png"),
            ("mobile", 390, 844, "14_mobile_responsive.png"),
        ]:
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_timeout(800)
            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            page.screenshot(path=str(OUT_DIR / fname), full_page=True)
            results["responsive_checks"][name] = {
                "viewport": f"{w}x{h}",
                "horizontal_overflow": overflow,
            }

        browser.close()

    (OUT_DIR / "saas_qa_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    print(json.dumps(run_saas_qa(), indent=2))
