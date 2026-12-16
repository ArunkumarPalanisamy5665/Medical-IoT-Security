import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  FileBarChart2,
  Lock,
  PlayCircle,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { PublicNavbar } from "@/components/layout/PublicNavbar";
import { Badge, Button, Card } from "@/components/ui/Primitives";

const CAPABILITIES = [
  {
    icon: BrainCircuit,
    title: "Leakage-Free ML Ensemble",
    desc: "Benchmarks Logistic Regression, Decision Tree, Random Forest, and XGBoost on 40 train-selected CICIoMT2024 flow features.",
  },
  {
    icon: PlayCircle,
    title: "Recorded Dataset Replay (SSE)",
    desc: "Hardware-free streaming of genuine held-out CICIoMT2024 test flows across Normal, Recon, DoS, DDoS, MQTT, and Spoofing.",
  },
  {
    icon: ShieldAlert,
    title: "0–100 Cybersecurity Risk Engine",
    desc: "Combines attack severity weight, calibrated model confidence, and flow anomaly norm into actionable Low–Critical tiers.",
  },
  {
    icon: Activity,
    title: "Explainable AI (SHAP)",
    desc: "Global feature importance and per-record TreeExplainer attributions clarify which network metrics drove each alert.",
  },
  {
    icon: Lock,
    title: "Enterprise Auth & Server-Side RBAC",
    desc: "Argon2id password hashing, HttpOnly session cookies, CSRF protection, Admin/Analyst separation, and full audit logging.",
  },
  {
    icon: FileBarChart2,
    title: "Executive CSV & PDF Reporting",
    desc: "One-click formula-safe CSV exports and formatted PDF cybersecurity assessment reports ready for SOC review.",
  },
];

const WORKFLOW_STEPS = [
  "1. Sign In (Admin / Analyst)",
  "2. Inspect Security Overview",
  "3. Replay Held-Out IoMT Flows",
  "4. Assess Risk & SHAP Drivers",
  "5. Export Audit-Ready Reports",
];

export function LandingPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <PublicNavbar />

      <main className="flex-1">
        {/* Hero */}
        <section className="mx-auto max-w-7xl px-4 pt-16 pb-14 sm:px-6 lg:pt-24">
          <div className="max-w-3xl space-y-6">
            <Badge variant="accent">
              <ShieldCheck className="h-3.5 w-3.5" />
              Dataset-Based Healthcare Cybersecurity Platform (CICIoMT2024)
            </Badge>
            <h1 className="text-3xl sm:text-5xl font-bold tracking-tight leading-tight">
              Medical IoT Security Assessment:{" "}
              <span className="text-[var(--accent-primary)]">
                Intelligent Cybersecurity Risk Evaluation
              </span>{" "}
              for Connected Healthcare Devices
            </h1>
            <p className="text-base sm:text-lg text-[var(--text-secondary)] leading-relaxed">
              Detect malicious IoMT network flows, classify attack vectors across MQTT, DoS, DDoS,
              Recon, and Spoofing scenarios, explain model decisions with SHAP, and govern SOC
              operations with role-based access control—100% software-based with zero physical
              medical hardware dependencies.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link to="/login">
                <Button size="lg" variant="primary">
                  Launch SOC Console
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/pricing">
                <Button size="lg" variant="outline">
                  View Plans & Quotas
                </Button>
              </Link>
            </div>
          </div>
        </section>

        {/* Capabilities Bento */}
        <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
          <div className="mb-8">
            <h2 className="text-2xl font-bold tracking-tight">Enterprise SOC & ML Capabilities</h2>
            <p className="text-sm text-[var(--text-secondary)] mt-1">
              Built on verified Python ML pipelines, FastAPI SSE streaming, and SQLite RBAC governance.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
            {CAPABILITIES.map((cap) => {
              const Icon = cap.icon;
              return (
                <Card key={cap.title} className="p-6 flex flex-col gap-3 hover:border-[var(--accent-primary)]/50">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--accent-primary)]/10 text-[var(--accent-primary)]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="text-base font-semibold">{cap.title}</h3>
                  <p className="text-sm text-[var(--text-secondary)] leading-relaxed">{cap.desc}</p>
                </Card>
              );
            })}
          </div>
        </section>

        {/* Hardware-Free Workflow */}
        <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
          <Card className="p-6 sm:p-8">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <h2 className="text-xl font-bold">Hardware-Free Demonstration Workflow</h2>
                <p className="text-sm text-[var(--text-secondary)] mt-1">
                  All threat detection and replay modules run on genuine held-out CICIoMT2024 records—never synthetic guesses or live hospital taps.
                </p>
              </div>
              <Link to="/login">
                <Button variant="secondary" size="md">
                  Start Walkthrough
                </Button>
              </Link>
            </div>
            <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {WORKFLOW_STEPS.map((step) => (
                <div
                  key={step}
                  className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-4 py-3 text-xs font-semibold text-[var(--text-primary)]"
                >
                  {step}
                </div>
              ))}
            </div>
          </Card>
        </section>
      </main>

      <footer className="border-t border-[var(--border-subtle)] bg-[var(--bg-surface)] py-6">
        <div className="mx-auto flex max-w-7xl flex-col sm:flex-row items-center justify-between gap-2 px-4 sm:px-6 text-xs text-[var(--text-muted)]">
          <span>Medical IoT Security Assessment Framework • Academic &amp; Enterprise Prototype</span>
          <span>Dataset-based cybersecurity evaluation • Not clinically certified</span>
        </div>
      </footer>
    </div>
  );
}
