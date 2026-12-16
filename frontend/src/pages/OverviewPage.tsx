import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertOctagon,
  Bell,
  Cpu,
  Database,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import type { EChartsOption } from "echarts";
import { api, extractApiError } from "@/lib/api";
import { EChartBox, useChartThemeTokens } from "@/components/charts/EChartBox";
import { SparklineMetricCard, ThreatRadarChart } from "@/components/charts/SocWidgets";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  ErrorState,
  RiskBadge,
  Skeleton,
} from "@/components/ui/Primitives";
import { formatNumber } from "@/lib/utils";

interface FlowAlert {
  Record_Index: number;
  Prediction: string;
  Attack_Category: string;
  Confidence_Pct: number;
  Risk_Score: number;
  Risk_Level: string;
  Risk_Explanation: string;
  Top_Recommendation: string;
}

export function OverviewPage() {
  const ct = useChartThemeTokens();
  const [bottomTab, setBottomTab] = useState<"alerts" | "posture">("alerts");
  const [sevFilter, setSevFilter] = useState<string>("All");
  const [selectedIdx, setSelectedIdx] = useState<number>(0);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: async () => (await api.get("/dashboard/overview")).data,
  });

  // Fetch genuine held-out sample flows for the Interceptor SOC table & master-detail inspector
  const { data: samplePreds } = useQuery({
    queryKey: ["overview-sample-alerts"],
    queryFn: async () =>
      (
        await api.post("/predict/demo", {
          sample_size: 25,
          idempotency_key: "overview-soc-sample-25",
        })
      ).data,
  });

  const alerts: FlowAlert[] = samplePreds?.predictions || [];
  const filteredAlerts = alerts.filter((a) =>
    sevFilter === "All" ? true : a.Risk_Level.toLowerCase() === sevFilter.toLowerCase()
  );

  useEffect(() => {
    if (filteredAlerts.length > 0 && !filteredAlerts.some((a) => a.Record_Index === selectedIdx)) {
      setSelectedIdx(filteredAlerts[0].Record_Index);
    }
  }, [sevFilter, alerts.length]);

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
        <Skeleton className="h-80 w-full" />
      </div>
    );
  }

  if (error) {
    return <ErrorState message={extractApiError(error)} onRetry={() => refetch()} />;
  }

  const profile = data?.dataset_profile;
  const evalSum = data?.eval_summary;
  const billing = data?.billing;
  const segments = data?.segment_trend || [];
  const modelComp = evalSum?.model_comparison || [];
  const catDist: Record<string, number> = profile?.category_distribution || {};

  const totalRows = profile?.row_count_total || 0;
  const maliciousRows = Object.entries(catDist)
    .filter(([k]) => !["normal", "benign"].includes(k.toLowerCase()))
    .reduce((acc, [, v]) => acc + v, 0);
  const bestModelRow = modelComp.find((m: { is_best: boolean }) => m.is_best);
  const malSampleCount = alerts.filter((a) => a.Prediction === "Malicious").length;
  const criticalSampleCount = alerts.filter((a) => ["High", "Critical"].includes(a.Risk_Level)).length;

  const selectedAlert =
    filteredAlerts.find((a) => a.Record_Index === selectedIdx) || filteredAlerts[0] || alerts[0];

  const segmentOption: EChartsOption = {
    tooltip: {
      trigger: "axis",
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.titleColor },
    },
    legend: { top: 0, textStyle: { color: ct.textColor, fontSize: 11 } },
    grid: { left: 45, right: 16, top: 34, bottom: 26 },
    xAxis: {
      type: "category",
      data: segments.map((s: { segment: string }) => s.segment),
      axisLabel: { color: ct.textColor, fontSize: 10 },
      axisLine: { lineStyle: { color: ct.gridColor } },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: ct.textColor, fontSize: 10 },
      splitLine: { lineStyle: { color: ct.gridColor } },
    },
    series: [
      {
        name: "Normal",
        type: "line",
        smooth: true,
        areaStyle: { opacity: 0.16 },
        itemStyle: { color: "#10B981" },
        data: segments.map((s: { normal: number }) => s.normal),
      },
      {
        name: "Malicious",
        type: "line",
        smooth: true,
        areaStyle: { opacity: 0.18 },
        itemStyle: { color: "#EF4444" },
        data: segments.map((s: { malicious: number }) => s.malicious),
      },
    ],
  };

  const modelBarOption: EChartsOption = {
    tooltip: {
      trigger: "axis",
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.titleColor },
    },
    grid: { left: 45, right: 20, top: 20, bottom: 28 },
    xAxis: {
      type: "category",
      data: modelComp.map((m: { model: string }) => m.model),
      axisLabel: { color: ct.textColor, fontSize: 11 },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: 1,
      axisLabel: { color: ct.textColor },
      splitLine: { lineStyle: { color: ct.gridColor } },
    },
    series: [
      {
        name: "Test Macro-F1",
        type: "bar",
        barMaxWidth: 36,
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
          color: (params) => (modelComp[params.dataIndex]?.is_best ? ct.accent : ct.secondary),
        },
        data: modelComp.map((m: { f1_macro: number }) => m.f1_macro),
      },
    ],
  };

  const severityWeightMap: Record<string, number> = {
    normal: 0,
    recon: 0.45,
    spoofing: 0.75,
    mqtt: 0.8,
    dos: 0.88,
    ddos: 0.95,
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Security Operations Overview</h1>
          <p className="text-xs text-[var(--text-secondary)]">
            Dataset-based IoMT threat intelligence ({data?.dataset_name || "CICIoMT2024_dataset.csv"})
          </p>
        </div>
        <Badge variant={evalSum ? "success" : "warning"}>
          <ShieldCheck className="h-3.5 w-3.5" />
          {data?.system_status}
        </Badge>
      </div>

      {/* Top 4 Sparkline KPI Cards (Interceptor Style) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <SparklineMetricCard
          label="Active High/Crit Alerts"
          value={criticalSampleCount}
          deltaText={`${malSampleCount} malicious in 25 held-out`}
          deltaPositive={false}
          icon={Bell}
          bars={[3, 5, 4, 7, 6, 9, Math.max(2, criticalSampleCount)]}
          accentColor="#F97316"
        />
        <SparklineMetricCard
          label="Malicious Flows (Dataset)"
          value={formatNumber(maliciousRows)}
          deltaText="5 attack categories"
          deltaPositive={false}
          icon={ShieldAlert}
          bars={[4, 6, 8, 7, 9, 8, 10]}
          accentColor="#EF4444"
        />
        <SparklineMetricCard
          label="Total Dataset Flows"
          value={formatNumber(totalRows)}
          deltaText={`${evalSum?.selected_features_count || 40} selected features`}
          deltaPositive={true}
          icon={Database}
          bars={[6, 7, 7, 8, 9, 9, 10]}
          accentColor="#38BDF8"
        />
        <SparklineMetricCard
          label="Champion Binary Model"
          value={evalSum?.best_binary_model || "XGBoost"}
          deltaText={
            bestModelRow
              ? `Acc ${(bestModelRow.accuracy * 100).toFixed(2)}% • F1 ${bestModelRow.f1_macro.toFixed(4)}`
              : "Ready"
          }
          deltaPositive={true}
          icon={Cpu}
          bars={[5, 7, 8, 9, 9, 10, 10]}
          accentColor="#10B981"
        />
      </div>

      {/* Middle Split Row: Segment Chart + High-Density Flow Table */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader>
            <div>
              <h2 className="text-sm font-semibold">Traffic Segment Overview</h2>
              <p className="text-[11px] text-[var(--text-muted)]">Normal vs Malicious flows across dataset windows</p>
            </div>
          </CardHeader>
          <CardContent>
            <EChartBox option={segmentOption} height={240} />
          </CardContent>
        </Card>

        <Card className="lg:col-span-7 overflow-hidden">
          <CardHeader>
            <div>
              <h2 className="text-sm font-semibold">Held-Out Threat Flow Detections</h2>
              <p className="text-[11px] text-[var(--text-muted)]">Click any flow to inspect in the Incident Panel below</p>
            </div>
            <Badge variant="accent" className="font-mono-tech">
              {billing?.plan_name || "Pro SOC"}
            </Badge>
          </CardHeader>
          <div className="overflow-x-auto max-h-[268px]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)] sticky top-0">
                <tr>
                  <th className="px-3 py-2">Flow #</th>
                  <th className="px-3 py-2">Classification</th>
                  <th className="px-3 py-2">Category</th>
                  <th className="px-3 py-2">Confidence</th>
                  <th className="px-3 py-2">Score</th>
                  <th className="px-3 py-2">Severity</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {alerts.slice(0, 12).map((row) => (
                  <tr
                    key={row.Record_Index}
                    onClick={() => {
                      setSelectedIdx(row.Record_Index);
                      setBottomTab("alerts");
                    }}
                    className={`cursor-pointer transition-colors hover:bg-[var(--bg-surface-alt)] ${
                      selectedAlert?.Record_Index === row.Record_Index ? "bg-[var(--accent-primary)]/10" : ""
                    }`}
                  >
                    <td className="px-3 py-2 font-mono-tech text-[var(--accent-primary)]">
                      FLOW-{String(row.Record_Index + 1001)}
                    </td>
                    <td className="px-3 py-2 font-medium">{row.Prediction}</td>
                    <td className="px-3 py-2">{row.Attack_Category}</td>
                    <td className="px-3 py-2 font-mono-tech">{row.Confidence_Pct}%</td>
                    <td className="px-3 py-2 font-mono-tech font-semibold">{row.Risk_Score}</td>
                    <td className="px-3 py-2">
                      <RiskBadge level={row.Risk_Level} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* Bottom Tabs: Alerts Master-Detail vs Security Posture */}
      <div className="flex items-center gap-2">
        <Button
          size="sm"
          variant={bottomTab === "alerts" ? "primary" : "outline"}
          onClick={() => setBottomTab("alerts")}
        >
          Alerts Inspector
        </Button>
        <Button
          size="sm"
          variant={bottomTab === "posture" ? "primary" : "outline"}
          onClick={() => setBottomTab("posture")}
        >
          Security Posture &amp; Benchmark
        </Button>
      </div>

      {bottomTab === "alerts" ? (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* Left Master List */}
          <Card className="lg:col-span-5 overflow-hidden">
            <CardHeader className="py-3">
              <span className="text-sm font-semibold">Alerts ({filteredAlerts.length})</span>
              <div className="flex flex-wrap gap-1">
                {["All", "Critical", "High", "Medium", "Low"].map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => setSevFilter(s)}
                    className={`rounded px-2 py-0.5 text-[11px] font-medium cursor-pointer transition-colors ${
                      sevFilter === s
                        ? "bg-[var(--accent-primary)] text-white"
                        : "text-[var(--text-muted)] hover:bg-[var(--bg-surface-alt)]"
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </CardHeader>
            <div className="divide-y divide-[var(--border-subtle)] max-h-[380px] overflow-y-auto">
              {filteredAlerts.map((item) => {
                const scoreInt = Math.round(item.Risk_Score);
                const badgeBg =
                  scoreInt >= 75
                    ? "bg-red-500 text-white"
                    : scoreInt >= 50
                    ? "bg-orange-500 text-white"
                    : scoreInt >= 25
                    ? "bg-amber-400 text-slate-950"
                    : "bg-emerald-500 text-slate-950";
                const isSelected = selectedAlert?.Record_Index === item.Record_Index;
                return (
                  <div
                    key={item.Record_Index}
                    onClick={() => setSelectedIdx(item.Record_Index)}
                    className={`flex items-center justify-between gap-3 px-4 py-3 cursor-pointer transition-colors hover:bg-[var(--bg-surface-alt)] ${
                      isSelected ? "bg-[var(--accent-primary)]/10" : ""
                    }`}
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span
                        className={`font-mono-tech flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-xs font-bold ${badgeBg}`}
                      >
                        {scoreInt}
                      </span>
                      <div className="min-w-0">
                        <div className="truncate text-xs font-semibold">
                          {item.Prediction === "Malicious"
                            ? `Potential ${item.Attack_Category} Activity Detected`
                            : "Benign IoMT Baseline Traffic"}
                        </div>
                        <div className="font-mono-tech text-[11px] text-[var(--text-muted)]">
                          FLOW-{item.Record_Index + 1001} • Conf {item.Confidence_Pct}%
                        </div>
                      </div>
                    </div>
                    {item.Risk_Score >= 50 && (
                      <AlertOctagon className="h-4 w-4 text-red-500 shrink-0" />
                    )}
                  </div>
                );
              })}
            </div>
          </Card>

          {/* Right Detail Inspector */}
          <Card className="lg:col-span-7 p-5">
            {selectedAlert ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-bold">
                      {selectedAlert.Prediction === "Malicious"
                        ? `Detected ${selectedAlert.Attack_Category} Flow Anomaly`
                        : "Normal IoMT Baseline Flow"}
                    </h3>
                    <p className="font-mono-tech text-[11px] text-[var(--text-muted)]">
                      Record FLOW-{selectedAlert.Record_Index + 1001} • Held-Out CICIoMT2024 Test Split
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <RiskBadge level={selectedAlert.Risk_Level} />
                    <Badge variant="accent">{evalSum?.best_binary_model || "XGBoost"}</Badge>
                  </div>
                </div>

                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                  {selectedAlert.Risk_Explanation}
                </p>

                <div className="grid grid-cols-1 gap-4 md:grid-cols-12 items-center">
                  <div className="md:col-span-7 grid grid-cols-2 gap-3 text-xs">
                    <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] p-3">
                      <div className="text-[var(--text-muted)]">Attack Category</div>
                      <div className="font-semibold mt-0.5">{selectedAlert.Attack_Category}</div>
                    </div>
                    <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] p-3">
                      <div className="text-[var(--text-muted)]">Model Confidence</div>
                      <div className="font-mono-tech font-semibold mt-0.5">{selectedAlert.Confidence_Pct}%</div>
                    </div>
                    <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] p-3">
                      <div className="text-[var(--text-muted)]">Risk Score</div>
                      <div className="font-mono-tech font-semibold mt-0.5">{selectedAlert.Risk_Score} / 100</div>
                    </div>
                    <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] p-3">
                      <div className="text-[var(--text-muted)]">Classification</div>
                      <div className="font-semibold mt-0.5">{selectedAlert.Prediction}</div>
                    </div>
                  </div>

                  <div className="md:col-span-5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] p-2">
                    <ThreatRadarChart
                      confidence={selectedAlert.Confidence_Pct}
                      riskScore={selectedAlert.Risk_Score}
                      severityWeight={
                        severityWeightMap[selectedAlert.Attack_Category.toLowerCase()] ?? 0.75
                      }
                      anomalyPct={Math.min(100, selectedAlert.Risk_Score * 0.9)}
                    />
                  </div>
                </div>

                {selectedAlert.Risk_Score >= 50 && (
                  <div className="rounded-lg bg-red-600/90 px-3.5 py-2 text-xs font-semibold text-white">
                    High-Severity IoMT Alert: Recommended Control — {selectedAlert.Top_Recommendation}
                  </div>
                )}
              </div>
            ) : null}
          </Card>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <CardHeader>
              <h2 className="text-sm font-semibold">Binary Classifier Benchmark (Test Macro-F1)</h2>
            </CardHeader>
            <CardContent>
              <EChartBox option={modelBarOption} height={260} />
            </CardContent>
          </Card>
          <Card className="lg:col-span-5 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Subscription &amp; Usage Metering</h2>
              <Badge variant="warning">Simulated Billing</Badge>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-[var(--border-subtle)] p-3">
                <div className="text-[var(--text-muted)]">Flows Analyzed</div>
                <div className="font-mono-tech text-lg font-bold mt-0.5">
                  {formatNumber(billing?.usage?.flows_analyzed ?? 0)}
                </div>
              </div>
              <div className="rounded-lg border border-[var(--border-subtle)] p-3">
                <div className="text-[var(--text-muted)]">Replay Runs</div>
                <div className="font-mono-tech text-lg font-bold mt-0.5">
                  {billing?.usage?.replay_runs ?? 0}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
              <Activity className="h-4 w-4 text-[var(--accent-primary)]" />
              <span>All metrics originate directly from CICIoMT2024 evaluation &amp; SQLite usage counters.</span>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
