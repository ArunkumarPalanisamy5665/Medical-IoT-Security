import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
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
  Badge,
  Button,
  Card,
  CardContent,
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

  const timelineOption: EChartsOption = {
    tooltip: { trigger: "axis", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    grid: { left: 45, right: 20, top: 20, bottom: 28 },
    xAxis: { type: "category", data: history.map((h) => `#${h.Step}`), axisLabel: { color: ct.textColor } },
    yAxis: { type: "value", min: 0, max: 100, axisLabel: { color: ct.textColor }, splitLine: { lineStyle: { color: ct.gridColor } } },
    series: [
      {
        name: "Risk Score",
        type: "line",
        smooth: true,
        lineStyle: { color: ct.accent, width: 2 },
        data: history.map((h) => ({
          value: h.Risk_Score,
          itemStyle: {
            color:
              h.Risk_Score >= 75
                ? "#EF4444"
                : h.Risk_Score >= 50
                ? "#F97316"
                : h.Risk_Score >= 25
                ? "#F59E0B"
                : "#10B981",
          },
        })),
      },
    ],
  };

  const catDist: Record<string, number> = st.category_distribution || {};
  const donutOption: EChartsOption = {
    tooltip: { trigger: "item", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    legend: { bottom: 0, textStyle: { color: ct.textColor, fontSize: 11 } },
    series: [
      {
        type: "pie",
        radius: ["50%", "75%"],
        center: ["50%", "44%"],
        label: { show: false },
        data: Object.entries(catDist).map(([name, value]) => ({ name, value })),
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
        data: shapContribs.map((c: { shap_value: number }) => ({
          value: c.shap_value,
          itemStyle: { color: c.shap_value >= 0 ? "#EF4444" : "#10B981" },
        })),
      },
    ],
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Recorded Dataset Replay Simulation</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Streams genuine unseen flows from the 15% held-out CICIoMT2024 test split via SSE. Ground-truth labels are stripped before inference.
          </p>
        </div>
        <Badge variant={isRunning ? "success" : st.status === "paused" ? "warning" : "default"}>
          {st.status.toUpperCase()}
        </Badge>
      </div>

      <Card className="p-3.5 border-sky-500/30 bg-sky-500/10 flex items-center gap-2.5 text-xs font-semibold text-sky-400">
        <Info className="h-4 w-4 shrink-0" />
        <span>Recorded Dataset Replay Simulation — No Live Medical Device Connection.</span>
      </Card>

      {error && <ErrorState message={error} />}

      {/* Controls */}
      <Card className="p-5 space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Scenario</label>
            <select
              value={scenario}
              onChange={(e) => setScenario(e.target.value)}
              disabled={isRunning}
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
            >
              {(initialData?.scenarios || ["Mixed Held-Out Stream", "Normal", "Recon", "DoS", "DDoS", "MQTT", "Spoofing"]).map((s: string) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Binary Model</label>
            <select
              value={binModel}
              onChange={(e) => setBinModel(e.target.value)}
              disabled={isRunning}
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
            >
              {(schema?.binary_models || []).map((m: string) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Multiclass Model</label>
            <select
              value={multiModel}
              onChange={(e) => setMultiModel(e.target.value)}
              disabled={isRunning}
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
            >
              {(schema?.multiclass_models || []).map((m: string) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
              Stream Length ({maxRecords})
            </label>
            <input
              type="range"
              min={10}
              max={120}
              step={10}
              value={maxRecords}
              disabled={isRunning}
              onChange={(e) => setMaxRecords(Number(e.target.value))}
              className="w-full accent-[var(--accent-primary)] mt-2"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
              Interval ({intervalSec}s) / Batch ({batchSize})
            </label>
            <div className="flex gap-2 items-center mt-1">
              <input
                type="range"
                min={0.2}
                max={3.0}
                step={0.2}
                value={intervalSec}
                onChange={(e) => setIntervalSec(Number(e.target.value))}
                className="w-full accent-[var(--accent-primary)]"
              />
              <select
                value={batchSize}
                onChange={(e) => setBatchSize(Number(e.target.value))}
                className="rounded border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-2 py-1 text-xs"
              >
                {[1, 2, 3, 4, 5].map((b) => (
                  <option key={b} value={b}>{b}/tick</option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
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
          {history.length > 0 && (
            <>
              <Button variant="outline" onClick={() => downloadExport("csv")} size="sm">
                <Download className="h-3.5 w-3.5" /> Export CSV
              </Button>
              <Button variant="outline" onClick={() => downloadExport("pdf")} size="sm">
                <Download className="h-3.5 w-3.5" /> Export PDF
              </Button>
            </>
          )}
        </div>
      </Card>

      {/* KPIs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <MetricCard label="Replayed Flows" value={`${st.replayed_count} / ${st.total_records}`} />
        <MetricCard
          label="Binary Accuracy"
          value={`${st.binary_accuracy_pct}%`}
          subtext={`${st.correct_binary} ok • ${st.incorrect_binary} err`}
        />
        <MetricCard
          label="Category Accuracy"
          value={`${st.category_accuracy_pct}%`}
          subtext={`${st.correct_category} ok • ${st.incorrect_category} err`}
        />
        <MetricCard label="Malicious Detected" value={st.malicious_detected} accentColor="#EF4444" />
        <MetricCard label="Mean Latency" value={`${st.mean_latency_ms} ms`} />
      </div>

      {history.length > 0 && (
        <>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-7">
              <CardHeader>
                <h2 className="text-sm font-semibold">Live Risk Score Timeline</h2>
              </CardHeader>
              <CardContent>
                <EChartBox option={timelineOption} height={260} />
              </CardContent>
            </Card>
            <Card className="lg:col-span-5">
              <CardHeader>
                <h2 className="text-sm font-semibold">Predicted Category Distribution</h2>
              </CardHeader>
              <CardContent>
                <EChartBox option={donutOption} height={260} />
              </CardContent>
            </Card>
          </div>

          <Card className="overflow-hidden">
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
                    <th className="px-3 py-2">Conf</th>
                    <th className="px-3 py-2">Risk</th>
                    <th className="px-3 py-2">Severity</th>
                    <th className="px-3 py-2">Primary Control</th>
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
                      <td className="px-3 py-2 font-mono-tech">{row.Confidence_Pct}%</td>
                      <td className="px-3 py-2 font-mono-tech">{row.Risk_Score}</td>
                      <td className="px-3 py-2"><RiskBadge level={row.Risk_Level} /></td>
                      <td className="px-3 py-2 max-w-xs truncate">{row.Top_Recommendation}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {/* On-demand SHAP & Controls */}
          <Card className="p-5 space-y-4">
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
                  className="font-mono-tech w-28 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-sm"
                />
              </div>
              <Button onClick={inspectStepShap} disabled={shapLoading}>
                <Sparkles className="h-4 w-4" />
                {shapLoading ? "Computing SHAP..." : "Explain Step with SHAP"}
              </Button>
            </div>

            {shapData && (
              <div className="space-y-3 pt-2">
                <p className="text-sm text-[var(--text-secondary)]">{shapData.risk_explanation}</p>
                <ul className="list-disc pl-5 text-xs space-y-1">
                  {(shapData.recommendations || []).map((r: string) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
                <EChartBox option={shapOption} height={260} />
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
