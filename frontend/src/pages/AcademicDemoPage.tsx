import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Activity,
  CheckCircle2,
  Download,
  GraduationCap,
  Maximize2,
  Minimize2,
  Network,
  Play,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { api, extractApiError } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  ErrorState,
  MetricCard,
  RiskBadge,
} from "@/components/ui/Primitives";
import { triggerBlobDownload } from "@/lib/utils";

export function AcademicDemoPage() {
  const qc = useQueryClient();
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [busyStep, setBusyStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [normalRes, setNormalRes] = useState<any>(null);
  const [maliciousRes, setMaliciousRes] = useState<any>(null);
  const [shapRes, setShapRes] = useState<any>(null);

  const { data: overview } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: async () => (await api.get("/dashboard/overview")).data,
  });

  const { data: evalData } = useQuery({
    queryKey: ["model-evaluation"],
    queryFn: async () => (await api.get("/models/evaluation")).data,
  });

  function toggleFullscreen() {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().then(() => setIsFullscreen(true)).catch(() => {});
    } else {
      document.exitFullscreen?.().then(() => setIsFullscreen(false)).catch(() => {});
    }
  }

  async function runOneClickReplay(scenario: "Normal" | "DDoS") {
    setBusyStep(scenario);
    setError(null);
    try {
      const { data: startData } = await api.post("/replay/start", {
        scenario,
        max_records: 5,
        interval_sec: 0.2,
        batch_size: 5,
      });
      // Wait briefly for SSE or fetch state via stream
      await new Promise<void>((resolve) => {
        const es = new EventSource("/api/replay/stream", { withCredentials: true });
        es.addEventListener("state", (ev) => {
          const parsed = JSON.parse((ev as MessageEvent).data);
          if (scenario === "Normal") setNormalRes(parsed);
          else setMaliciousRes(parsed);
          if (parsed.status !== "running") {
            es.close();
            resolve();
          }
        });
        es.addEventListener("error", () => {
          es.close();
          resolve();
        });
        setTimeout(() => {
          es.close();
          resolve();
        }, 5000);
      });
      if (!startData) return;
      qc.invalidateQueries({ queryKey: ["billing-status"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusyStep(null);
    }
  }

  async function runDemoShap() {
    setBusyStep("shap");
    setError(null);
    try {
      const { data } = await api.post("/replay/shap", { step: 1 });
      setShapRes(data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusyStep(null);
    }
  }

  async function downloadPdf() {
    setBusyStep("pdf");
    try {
      const res = await api.get("/reports/export/pdf", { responseType: "blob" });
      triggerBlobDownload(res.data, "iomt_academic_security_report.pdf");
      qc.invalidateQueries({ queryKey: ["billing-status"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusyStep(null);
    }
  }

  const bestBin = evalData?.summary?.best_binary_model || "XGBoost";
  const binAcc = evalData?.summary?.binary_metrics?.[bestBin]?.test?.accuracy;
  const multiAcc = evalData?.summary?.multiclass_metrics?.[bestBin]?.test?.accuracy;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Badge variant="accent">
              <GraduationCap className="h-3.5 w-3.5" /> Academic Mode
            </Badge>
            <Badge variant="default">Hardware-Free Demonstration</Badge>
          </div>
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight mt-2">
            Medical IoT Security Assessment: Guided College Demonstration
          </h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)]">
            Dataset-based CICIoMT2024 evaluation • Recorded traffic replay • Real ML, Risk &amp; SHAP XAI
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={toggleFullscreen}>
          {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          {isFullscreen ? "Exit Fullscreen" : "Presentation Fullscreen"}
        </Button>
      </div>

      {error && <ErrorState message={error} />}

      {/* Summary Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="CICIoMT2024 Flows"
          value={(overview?.dataset_profile?.row_count_total || 35530).toLocaleString()}
          subtext="6 categories (Normal + 5 attacks)"
        />
        <MetricCard
          label="Binary Accuracy"
          value={binAcc ? `${(binAcc * 100).toFixed(2)}%` : "—"}
          subtext={`Champion: ${bestBin}`}
          accentColor="#10B981"
        />
        <MetricCard
          label="Multiclass Accuracy"
          value={multiAcc ? `${(multiAcc * 100).toFixed(2)}%` : "—"}
          subtext="Standalone Test Split"
          accentColor="#38BDF8"
        />
        <MetricCard
          label="Virtual Hospital"
          value="7 Nodes"
          subtext="Illustrative IoMT Topology"
        />
      </div>

      {/* Step-by-Step Guided Demo Cards */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Step 1 & 2: Virtual Hospital + Normal Traffic */}
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">1. Virtual Hospital &amp; Normal Traffic Replay</h2>
            <Link to="/app/hospital">
              <Button size="sm" variant="outline">
                <Network className="h-3.5 w-3.5" /> Open Virtual Hospital
              </Button>
            </Link>
          </div>
          <p className="text-xs text-[var(--text-secondary)]">
            Replay 5 genuine held-out <strong>Normal</strong> CICIoMT2024 flows through the cached ML model to verify baseline Low-risk classification.
          </p>
          <Button onClick={() => runOneClickReplay("Normal")} disabled={busyStep !== null} size="sm">
            <Play className="h-3.5 w-3.5" />
            {busyStep === "Normal" ? "Replaying Normal Flows..." : "Run Recorded Normal Traffic"}
          </Button>
          {normalRes?.history?.length > 0 && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-3 text-xs space-y-1">
              <div className="font-semibold text-emerald-400 flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" />
                Replayed {normalRes.replayed_count} Normal Flows — Binary Accuracy: {normalRes.binary_accuracy_pct}%
              </div>
              <div className="font-mono-tech text-[var(--text-muted)]">
                Latest: Actual={normalRes.history[0].Actual_Category} | Predicted={normalRes.history[0].Predicted_Category} | Risk={normalRes.history[0].Risk_Score}
              </div>
            </div>
          )}
        </Card>

        {/* Step 3: Malicious Traffic Replay */}
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">2. Recorded Malicious Traffic (DDoS)</h2>
            <Link to="/app/incidents">
              <Button size="sm" variant="outline">
                <ShieldAlert className="h-3.5 w-3.5" /> View Alerts &amp; Incidents
              </Button>
            </Link>
          </div>
          <p className="text-xs text-[var(--text-secondary)]">
            Replay 5 genuine held-out <strong>DDoS</strong> flows. Malicious detections automatically generate persistent SQLite alerts.
          </p>
          <Button variant="danger" onClick={() => runOneClickReplay("DDoS")} disabled={busyStep !== null} size="sm">
            <Play className="h-3.5 w-3.5" />
            {busyStep === "DDoS" ? "Replaying Attack Flows..." : "Run Recorded DDoS Attack"}
          </Button>
          {maliciousRes?.history?.length > 0 && (
            <div className="rounded-lg border border-red-500/30 bg-red-500/5 p-3 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-red-400">
                  Detected {maliciousRes.malicious_detected} / {maliciousRes.replayed_count} Malicious Flows
                </span>
                <RiskBadge level={maliciousRes.history[0].Risk_Level} />
              </div>
              <div className="font-mono-tech text-[var(--text-muted)]">
                Actual={maliciousRes.history[0].Actual_Category} | Predicted={maliciousRes.history[0].Predicted_Category} | Risk={maliciousRes.history[0].Risk_Score}/100
              </div>
            </div>
          )}
        </Card>

        {/* Step 4: SHAP Explainability */}
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">3. Explainable AI (SHAP Attribution)</h2>
            <Link to="/app/xai">
              <Button size="sm" variant="outline">
                <Activity className="h-3.5 w-3.5" /> Full XAI View
              </Button>
            </Link>
          </div>
          <p className="text-xs text-[var(--text-secondary)]">
            Inspect which network flow features drove the latest replayed prediction.
          </p>
          <Button variant="secondary" onClick={runDemoShap} disabled={busyStep !== null || (!normalRes && !maliciousRes)} size="sm">
            <Sparkles className="h-3.5 w-3.5" />
            {busyStep === "shap" ? "Computing SHAP..." : "Explain Latest Replayed Flow"}
          </Button>
          {shapRes?.explanation?.top_factors && (
            <div className="space-y-1.5 text-xs">
              <div className="font-semibold">Top Feature Drivers ({shapRes.binary_model}):</div>
              {shapRes.explanation.top_factors.slice(0, 4).map((c: any) => (
                <div key={c.feature} className="flex justify-between font-mono-tech border-b border-[var(--border-subtle)] py-1">
                  <span>{c.feature}</span>
                  <span className={c.shap_value >= 0 ? "text-red-400" : "text-emerald-400"}>
                    {c.shap_value >= 0 ? "+" : ""}{c.shap_value}
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Step 5: Report Generation */}
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">4. Model Evaluation &amp; Security Report</h2>
            <Link to="/app/models">
              <Button size="sm" variant="outline">Model Benchmark</Button>
            </Link>
          </div>
          <p className="text-xs text-[var(--text-secondary)]">
            Export an executive PDF Security Assessment Report summarizing CICIoMT2024 evaluation, SHAP drivers, and cybersecurity disclaimers.
          </p>
          <Button onClick={downloadPdf} disabled={busyStep !== null} size="sm">
            <Download className="h-3.5 w-3.5" />
            {busyStep === "pdf" ? "Generating PDF..." : "Download PDF Security Report"}
          </Button>
        </Card>
      </div>
    </div>
  );
}
