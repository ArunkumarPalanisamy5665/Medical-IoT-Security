import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertOctagon,
  Download,
  Info,
  Pause,
  Play,
  RotateCcw,
  Sparkles,
  Square,
} from "lucide-react";
import type { EChartsOption } from "echarts";
import { api, extractApiError } from "@/lib/api";
import { EChartBox, useChartThemeTokens } from "@/components/charts/EChartBox";
import {
  IoMTTopologyGraph,
  MiniProgressRings,
  SemiCircleAlertGauge,
} from "@/components/charts/SocWidgets";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  ErrorState,
  MetricCard,
  RiskBadge,
} from "@/components/ui/Primitives";
import { triggerBlobDownload } from "@/lib/utils";

interface ReplayRecord {
  Step: number;
  Timestamp: string;
  Actual_Binary: string;
  Predicted_Binary: string;
  Binary_Match: boolean;
  Actual_Category: string;
  Predicted_Category: string;
  Category_Match: boolean;
  Confidence_Pct: number;
  Risk_Score: number;
  Risk_Level: string;
  Top_Recommendation: string;
  Latency_Ms: number;
}

export function ReplayPage() {
  const ct = useChartThemeTokens();
  const qc = useQueryClient();
  const esRef = useRef<EventSource | null>(null);

  const [railTab, setRailTab] = useState<"overview" | "logs" | "devices">("overview");
  const [mapMode, setMapMode] = useState<"network" | "heatmap">("network");
  const [scenario, setScenario] = useState("Mixed Held-Out Stream");
  const [maxRecords, setMaxRecords] = useState(40);
  const [intervalSec, setIntervalSec] = useState(0.6);
  const [batchSize, setBatchSize] = useState(1);
  const [binModel, setBinModel] = useState("");
  const [multiModel, setMultiModel] = useState("");
  const [replayState, setReplayState] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedStep, setSelectedStep] = useState<number>(1);
  const [shapData, setShapData] = useState<any>(null);
  const [shapLoading, setShapLoading] = useState(false);

  const { data: schema } = useQuery({
    queryKey: ["predict-schema"],
    queryFn: async () => (await api.get("/predict/schema")).data,
  });

  const { data: initialData } = useQuery({
    queryKey: ["replay-initial"],
    queryFn: async () => (await api.get("/replay/state")).data,
  });

  useEffect(() => {
    if (initialData?.state && !replayState) {
      setReplayState(initialData.state);
    }
  }, [initialData]);

  useEffect(() => {
    if (schema?.ready) {
      if (!binModel && schema.best_binary_model) setBinModel(schema.best_binary_model);
      if (!multiModel && schema.best_multiclass_model) setMultiModel(schema.best_multiclass_model);
    }
  }, [schema]);

  useEffect(() => {
    return () => {
      esRef.current?.close();
    };
  }, []);

  function openSseStream() {
    esRef.current?.close();
    const es = new EventSource("/api/replay/stream", { withCredentials: true });
    esRef.current = es;

    es.addEventListener("state", (ev) => {
      const parsed = JSON.parse((ev as MessageEvent).data);
      setReplayState(parsed);
      if (parsed.replayed_count > 0) {
        setSelectedStep(parsed.replayed_count);
      }
      if (parsed.status !== "running") {
        es.close();
        qc.invalidateQueries({ queryKey: ["billing-status"] });
      }
    });

    es.addEventListener("quota_exceeded", (ev) => {
      const parsed = JSON.parse((ev as MessageEvent).data);
      setError(parsed.detail || "Monthly flow quota exceeded.");
      if (parsed.state) setReplayState(parsed.state);
      es.close();
      qc.invalidateQueries({ queryKey: ["billing-status"] });
    });

    es.addEventListener("error", () => {
      es.close();
    });
  }

  async function handleStart() {
    setError(null);
    setShapData(null);
    try {
      const { data } = await api.post("/replay/start", {
        scenario,
        max_records: maxRecords,
        interval_sec: intervalSec,
        batch_size: batchSize,
        binary_model: binModel || undefined,
        multiclass_model: multiModel || undefined,
      });
      setReplayState(data.state);
      qc.invalidateQueries({ queryKey: ["billing-status"] });
      openSseStream();
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function handleControl(action: "pause" | "resume" | "stop" | "reset") {
    setError(null);
    if (action === "pause" || action === "stop" || action === "reset") {
      esRef.current?.close();
    }
    try {
      const { data } = await api.post("/replay/control", {
        action,
        interval_sec: intervalSec,
        batch_size: batchSize,
      });
      setReplayState(data.state);
      if (action === "resume" && data.state.status === "running") {
        openSseStream();
      }
      if (action === "reset") setShapData(null);
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function inspectStepShap() {
    setShapLoading(true);
    setError(null);
    try {
      const { data } = await api.post("/replay/shap", { step: selectedStep });
      setShapData(data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setShapLoading(false);
    }
  }

  async function downloadExport(kind: "csv" | "pdf") {
    try {
      const res = await api.get(`/replay/export-${kind}`, { responseType: "blob" });
      triggerBlobDownload(
        res.data,
        kind === "csv" ? "iomt_replay_assessment.csv" : "iomt_replay_security_report.pdf"
      );
      qc.invalidateQueries({ queryKey: ["billing-status"] });
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  const st = replayState || {
    status: "idle",
    replayed_count: 0,
    total_records: 0,
    binary_accuracy_pct: 0,
    category_accuracy_pct: 0,
    correct_binary: 0,
    incorrect_binary: 0,
    correct_category: 0,
    incorrect_category: 0,
    malicious_detected: 0,
    mean_latency_ms: 0,
    category_distribution: {},
    history: [],
  };

  const history: ReplayRecord[] = st.history || [];
  const isRunning = st.status === "running";
  const catDist: Record<string, number> = st.category_distribution || {};
  const totalReplayed = Math.max(1, history.length);
  const malPct = history.length > 0 ? (st.malicious_detected / history.length) * 100 : 0;
  const critCount = history.filter((h) => h.Risk_Level === "Critical").length;
  const warnCount = history.filter((h) => ["High", "Medium"].includes(h.Risk_Level)).length;
  const critPct = (critCount / totalReplayed) * 100;
  const warnPct = (warnCount / totalReplayed) * 100;

  const dosCount = (catDist["DoS"] || 0) + (catDist["DDoS"] || 0);
  const otherAtkCount = (catDist["MQTT"] || 0) + (catDist["Recon"] || 0) + (catDist["Spoofing"] || 0);
  const normCount = catDist["Normal"] || 0;

  const latestIssue = [...history].reverse().find((h) => h.Predicted_Binary === "Malicious") || history[history.length - 1];

  const timelineOption: EChartsOption = {
    tooltip: { trigger: "axis", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    grid: { left: 32, right: 12, top: 14, bottom: 22 },
    xAxis: { type: "category", data: history.map((h) => `#${h.Step}`), axisLabel: { color: ct.textColor, fontSize: 10 } },
    yAxis: { type: "value", min: 0, max: 100, axisLabel: { color: ct.textColor, fontSize: 10 }, splitLine: { lineStyle: { color: ct.gridColor } } },
    series: [
      {
        name: "Risk",
        type: "line",
        smooth: true,
        areaStyle: { opacity: 0.16, color: "#4ADE80" },
        lineStyle: { color: "#4ADE80", width: 2 },
        showSymbol: false,
        data: history.map((h) => h.Risk_Score),
      },
      {
        name: "Conf",
        type: "line",
        smooth: true,
        lineStyle: { color: ct.textColor, width: 1, type: "dashed" },
        showSymbol: false,
        data: history.map((h) => h.Confidence_Pct),
      },
    ],
  };

  const shapContribs = (shapData?.explanation?.contributions || []).slice(0, 8).reverse();
  const shapOption: EChartsOption = {
    tooltip: { trigger: "axis", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    grid: { left: 155, right: 20, top: 12, bottom: 24 },
    xAxis: { type: "value", axisLabel: { color: ct.textColor }, splitLine: { lineStyle: { color: ct.gridColor } } },
    yAxis: { type: "category", data: shapContribs.map((c: { feature: string }) => c.feature), axisLabel: { color: ct.textColor, fontSize: 11 } },
    series: [
      {
        type: "bar",
        barMaxWidth: 16,
        data: shapContribs.map((c: { shap_value: number }) => ({
          value: c.shap_value,
          itemStyle: { color: c.shap_value >= 0 ? "#EF4444" : "#10B981" },
        })),
      },
    ],
  };

  return (
    <div className="space-y-5">
      {/* Top Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Map Investigation &amp; Recorded Dataset Replay</h1>
          <p className="text-xs text-[var(--text-secondary)]">
            Interactive IoMT topology &amp; live SSE replay on 15% held-out CICIoMT2024 test flows.
          </p>
        </div>
        <Badge variant={isRunning ? "success" : st.status === "paused" ? "warning" : "default"}>
          {st.status.toUpperCase()}
        </Badge>
      </div>

      <Card className="p-3 border-sky-500/30 bg-sky-500/10 flex items-center gap-2.5 text-xs font-semibold text-sky-400">
        <Info className="h-4 w-4 shrink-0" />
        <span>Recorded Dataset Replay Simulation — No Live Medical Device Connection.</span>
      </Card>

      {error && <ErrorState message={error} />}

      {/* Reference 1 Two-Column Layout: Left Telemetry Rail + Right Map/Replay Canvas */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left Telemetry Rail (Reference 1) */}
        <div className="lg:col-span-4 space-y-4">
          {/* Segmented Tabs: Overview | Logs | Devices */}
          <Card className="p-1.5 grid grid-cols-3 gap-1">
            {(["overview", "logs", "devices"] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setRailTab(t)}
                className={`rounded-lg py-1.5 text-xs font-semibold capitalize transition-colors cursor-pointer ${
                  railTab === t
                    ? "bg-[var(--bg-surface-alt)] text-[var(--text-primary)] border border-[var(--border-subtle)]"
                    : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                {t}
              </button>
            ))}
          </Card>

          {railTab === "overview" && (
            <>
              <Card className="p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold">Active Flows Timeline</span>
                  <span className="font-mono-tech text-xs text-emerald-400">
                    {st.replayed_count}/{st.total_records}
                  </span>
                </div>
                <EChartBox option={timelineOption} height={145} />
              </Card>

              <Card className="p-4">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-xs font-semibold">Alerts</span>
                  <span className="text-[11px] text-[var(--text-muted)]">Malicious Ratio</span>
                </div>
                <SemiCircleAlertGauge
                  percent={malPct}
                  subtitle={`Flows: ${st.malicious_detected} / ${history.length}`}
                  criticalPct={critPct || 15}
                  warningPct={warnPct || 25}
                />
                <div className="flex justify-center gap-4 text-[10px] text-[var(--text-muted)]">
                  <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-red-500" /> Critical</span>
                  <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-amber-400" /> Warnings</span>
                  <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-slate-600" /> Normal</span>
                </div>
              </Card>

              <Card className="p-4 space-y-2">
                <span className="text-xs font-semibold">Distribution of Traffic</span>
                <MiniProgressRings
                  items={[
                    { label: "Normal", pct: Math.round((normCount / totalReplayed) * 100), count: normCount, color: "#10B981" },
                    { label: "DoS / DDoS", pct: Math.round((dosCount / totalReplayed) * 100), count: dosCount, color: "#EF4444" },
                    { label: "MQTT / Recon", pct: Math.round((otherAtkCount / totalReplayed) * 100), count: otherAtkCount, color: "#38BDF8" },
                  ]}
                />
              </Card>

              <Card className="p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold">Critical Issues</span>
                  <Badge variant="danger">{critCount + warnCount}</Badge>
                </div>
                {latestIssue ? (
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2.5">
                    <div className="min-w-0">
                      <div className="text-xs font-semibold truncate">
                        {latestIssue.Predicted_Category} • Step #{latestIssue.Step}
                      </div>
                      <div className="font-mono-tech text-[11px] text-[var(--text-muted)] truncate">
                        Actual: {latestIssue.Actual_Category} • Score {latestIssue.Risk_Score}
                      </div>
                    </div>
                    <AlertOctagon className="h-4 w-4 text-amber-400 shrink-0" />
                  </div>
                ) : (
                  <p className="text-xs text-[var(--text-muted)]">Start replay to monitor critical alerts.</p>
                )}
              </Card>
            </>
          )}

          {railTab === "logs" && (
            <Card className="p-3 space-y-2 max-h-[540px] overflow-y-auto">
              <div className="text-xs font-semibold px-1">Recent Replayed Flows ({history.length})</div>
              {history.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)] px-1">No flows replayed yet.</p>
              ) : (
                [...history].reverse().map((row) => (
                  <div
                    key={row.Step}
                    onClick={() => setSelectedStep(row.Step)}
                    className={`rounded-lg border border-[var(--border-subtle)] p-2.5 text-xs cursor-pointer hover:bg-[var(--bg-surface-alt)] ${
                      selectedStep === row.Step ? "border-[var(--accent-primary)]" : ""
                    }`}
                  >
                    <div className="flex justify-between font-semibold">
                      <span>#{row.Step} • {row.Predicted_Category}</span>
                      <RiskBadge level={row.Risk_Level} />
                    </div>
                    <div className="font-mono-tech text-[11px] text-[var(--text-muted)] mt-1">
                      Actual: {row.Actual_Category} • Conf: {row.Confidence_Pct}%
                    </div>
                  </div>
                ))
              )}
            </Card>
          )}

          {railTab === "devices" && (
            <Card className="p-4 space-y-3">
              <div className="text-xs font-semibold">Replay &amp; Model Configuration</div>
              <div>
                <label className="block text-[11px] text-[var(--text-muted)] mb-1">Scenario</label>
                <select
                  value={scenario}
                  onChange={(e) => setScenario(e.target.value)}
                  disabled={isRunning}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-xs"
                >
                  {(initialData?.scenarios || ["Mixed Held-Out Stream", "Normal", "Recon", "DoS", "DDoS", "MQTT", "Spoofing"]).map((s: string) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-[var(--text-muted)] mb-1">Binary Model</label>
                <select
                  value={binModel}
                  onChange={(e) => setBinModel(e.target.value)}
                  disabled={isRunning}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-xs"
                >
                  {(schema?.binary_models || []).map((m: string) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-[var(--text-muted)] mb-1">Multiclass Model</label>
                <select
                  value={multiModel}
                  onChange={(e) => setMultiModel(e.target.value)}
                  disabled={isRunning}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-xs"
                >
                  {(schema?.multiclass_models || []).map((m: string) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-[var(--text-muted)] mb-1">Stream Length: {maxRecords}</label>
                <input
                  type="range"
                  min={10}
                  max={120}
                  step={10}
                  value={maxRecords}
                  disabled={isRunning}
                  onChange={(e) => setMaxRecords(Number(e.target.value))}
                  className="w-full accent-[var(--accent-primary)]"
                />
              </div>
              <div>
                <label className="block text-[11px] text-[var(--text-muted)] mb-1">Interval: {intervalSec}s</label>
                <input
                  type="range"
                  min={0.2}
                  max={3.0}
                  step={0.2}
                  value={intervalSec}
                  onChange={(e) => setIntervalSec(Number(e.target.value))}
                  className="w-full accent-[var(--accent-primary)]"
                />
              </div>
              <div>
                <label className="block text-[11px] text-[var(--text-muted)] mb-1">Flows per Tick</label>
                <select
                  value={batchSize}
                  onChange={(e) => setBatchSize(Number(e.target.value))}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-xs"
                >
                  {[1, 2, 3, 4, 5].map((b) => (
                    <option key={b} value={b}>{b} flow(s)/tick</option>
                  ))}
                </select>
              </div>
            </Card>
          )}
        </div>

        {/* Right Interactive Topology Canvas + Controls (Reference 1) */}
        <div className="lg:col-span-8 space-y-4">
          <Card className="p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] p-0.5">
                <button
                  type="button"
                  onClick={() => setMapMode("network")}
                  className={`rounded-md px-3 py-1 text-xs font-semibold cursor-pointer ${
                    mapMode === "network" ? "bg-[var(--bg-surface)] text-[var(--text-primary)]" : "text-[var(--text-muted)]"
                  }`}
                >
                  Network
                </button>
                <button
                  type="button"
                  onClick={() => setMapMode("heatmap")}
                  className={`rounded-md px-3 py-1 text-xs font-semibold cursor-pointer ${
                    mapMode === "heatmap" ? "bg-[var(--bg-surface)] text-[var(--text-primary)]" : "text-[var(--text-muted)]"
                  }`}
                >
                  Heatmap
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={scenario}
                  onChange={(e) => setScenario(e.target.value)}
                  disabled={isRunning}
                  aria-label="Replay scenario"
                  className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-2.5 py-1.5 text-xs"
                >
                  {(initialData?.scenarios || ["Mixed Held-Out Stream", "Normal", "Recon", "DoS", "DDoS", "MQTT", "Spoofing"]).map((s: string) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
                <Button onClick={handleStart} disabled={isRunning} size="sm">
                  <Play className="h-3.5 w-3.5" /> Start
                </Button>
                <Button variant="outline" onClick={() => handleControl("pause")} disabled={!isRunning} size="sm">
                  <Pause className="h-3.5 w-3.5" /> Pause
                </Button>
                <Button variant="outline" onClick={() => handleControl("resume")} disabled={st.status !== "paused"} size="sm">
                  <Play className="h-3.5 w-3.5" /> Resume
                </Button>
                <Button variant="danger" onClick={() => handleControl("stop")} disabled={!isRunning && st.status !== "paused"} size="sm">
                  <Square className="h-3.5 w-3.5" /> Stop
                </Button>
                <Button variant="ghost" onClick={() => handleControl("reset")} size="sm">
                  <RotateCcw className="h-3.5 w-3.5" /> Reset
                </Button>
              </div>
            </div>

            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-2">
              <IoMTTopologyGraph
                mode={mapMode}
                categoryCounts={catDist}
                latestCategory={latestIssue?.Predicted_Category}
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--text-muted)]">
              <span>Simulated Dataset Topology — Node colors react to live held-out CICIoMT2024 replay predictions.</span>
              {history.length > 0 && (
                <div className="flex gap-2">
                  <Button variant="outline" onClick={() => downloadExport("csv")} size="sm">
                    <Download className="h-3.5 w-3.5" /> Export CSV
                  </Button>
                  <Button variant="outline" onClick={() => downloadExport("pdf")} size="sm">
                    <Download className="h-3.5 w-3.5" /> Export PDF
                  </Button>
                </div>
              )}
            </div>
          </Card>

          {/* KPI Strip */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <MetricCard label="Binary Accuracy" value={`${st.binary_accuracy_pct}%`} subtext={`${st.correct_binary} ok / ${st.incorrect_binary} err`} />
            <MetricCard label="Category Accuracy" value={`${st.category_accuracy_pct}%`} subtext={`${st.correct_category} ok / ${st.incorrect_category} err`} />
            <MetricCard label="Malicious Detected" value={st.malicious_detected} accentColor="#EF4444" />
            <MetricCard label="Mean Latency" value={`${st.mean_latency_ms} ms`} />
          </div>
        </div>
      </div>

      {/* Live Prediction History + SHAP Inspector */}
      {history.length > 0 && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <Card className="lg:col-span-7 overflow-hidden">
            <CardHeader>
              <h2 className="text-sm font-semibold">Live Prediction History (Newest First)</h2>
            </CardHeader>
            <div className="overflow-x-auto max-h-72">
              <table className="w-full text-left text-xs">
                <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)] sticky top-0">
                  <tr>
                    <th className="px-3 py-2">Step</th>
                    <th className="px-3 py-2">Actual</th>
                    <th className="px-3 py-2">Predicted</th>
                    <th className="px-3 py-2">Match</th>
                    <th className="px-3 py-2">Score</th>
                    <th className="px-3 py-2">Severity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {[...history].reverse().map((row) => (
                    <tr
                      key={row.Step}
                      onClick={() => setSelectedStep(row.Step)}
                      className="cursor-pointer hover:bg-[var(--bg-surface-alt)]/60"
                    >
                      <td className="px-3 py-2 font-mono-tech">#{row.Step}</td>
                      <td className="px-3 py-2">{row.Actual_Category}</td>
                      <td className="px-3 py-2 font-semibold">{row.Predicted_Category}</td>
                      <td className="px-3 py-2">
                        <Badge variant={row.Category_Match ? "success" : "danger"}>
                          {row.Category_Match ? "OK" : "MISS"}
                        </Badge>
                      </td>
                      <td className="px-3 py-2 font-mono-tech">{row.Risk_Score}</td>
                      <td className="px-3 py-2"><RiskBadge level={row.Risk_Level} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card className="lg:col-span-5 p-5 space-y-3">
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Inspect Replayed Step #
                </label>
                <input
                  type="number"
                  min={1}
                  max={history.length}
                  value={selectedStep}
                  onChange={(e) => setSelectedStep(Number(e.target.value))}
                  className="font-mono-tech w-24 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-sm"
                />
              </div>
              <Button onClick={inspectStepShap} disabled={shapLoading} size="sm">
                <Sparkles className="h-4 w-4" />
                {shapLoading ? "Computing..." : "Explain Step with SHAP"}
              </Button>
            </div>

            {shapData && (
              <div className="space-y-2">
                <p className="text-xs text-[var(--text-secondary)]">{shapData.risk_explanation}</p>
                <ul className="list-disc pl-4 text-[11px] space-y-0.5 text-[var(--text-muted)]">
                  {(shapData.recommendations || []).map((r: string) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
                <EChartBox option={shapOption} height={220} />
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
