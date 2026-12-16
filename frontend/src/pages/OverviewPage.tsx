import { useQuery } from "@tanstack/react-query";
import { Activity, Cpu, Database, ShieldAlert, ShieldCheck } from "lucide-react";
import type { EChartsOption } from "echarts";
import { api, extractApiError } from "@/lib/api";
import { EChartBox, useChartThemeTokens } from "@/components/charts/EChartBox";
import {
  Badge,
  Card,
  CardContent,
  CardHeader,
  ErrorState,
  MetricCard,
  Skeleton,
} from "@/components/ui/Primitives";
import { formatNumber } from "@/lib/utils";

export function OverviewPage() {
  const ct = useChartThemeTokens();
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: async () => (await api.get("/dashboard/overview")).data,
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Skeleton className="h-80 w-full" />
          <Skeleton className="h-80 w-full" />
        </div>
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
  const normalRows = totalRows - maliciousRows;
  const bestModelRow = modelComp.find((m: { is_best: boolean }) => m.is_best);

  const segmentOption: EChartsOption = {
    tooltip: {
      trigger: "axis",
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.titleColor },
    },
    legend: { top: 0, textStyle: { color: ct.textColor } },
    grid: { left: 45, right: 20, top: 38, bottom: 28 },
    xAxis: {
      type: "category",
      data: segments.map((s: { segment: string }) => s.segment),
      axisLabel: { color: ct.textColor },
      axisLine: { lineStyle: { color: ct.gridColor } },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: ct.textColor },
      splitLine: { lineStyle: { color: ct.gridColor } },
    },
    series: [
      {
        name: "Normal",
        type: "line",
        smooth: true,
        areaStyle: { opacity: 0.18 },
        itemStyle: { color: "#10B981" },
        data: segments.map((s: { normal: number }) => s.normal),
      },
      {
        name: "Malicious",
        type: "line",
        smooth: true,
        areaStyle: { opacity: 0.2 },
        itemStyle: { color: "#EF4444" },
        data: segments.map((s: { malicious: number }) => s.malicious),
      },
    ],
  };

  const catColors: Record<string, string> = {
    normal: "#10B981",
    ddos: "#EF4444",
    dos: "#F97316",
    mqtt: "#8B5CF6",
    spoofing: "#F59E0B",
    recon: "#38BDF8",
  };

  const donutOption: EChartsOption = {
    tooltip: {
      trigger: "item",
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.titleColor },
    },
    legend: {
      bottom: 0,
      textStyle: { color: ct.textColor, fontSize: 11 },
    },
    series: [
      {
        type: "pie",
        radius: ["50%", "76%"],
        center: ["50%", "44%"],
        label: { show: false },
        data: Object.entries(catDist).map(([name, value]) => ({
          name,
          value,
          itemStyle: { color: catColors[name.toLowerCase()] || ct.accent },
        })),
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
    grid: { left: 45, right: 20, top: 20, bottom: 32 },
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
        name: "Test Macro F1",
        type: "bar",
        barMaxWidth: 38,
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
          color: (params) => (modelComp[params.dataIndex]?.is_best ? ct.accent : ct.secondary),
        },
        data: modelComp.map((m: { f1_macro: number }) => m.f1_macro),
      },
    ],
  };

  const flowLimit = billing?.limits?.monthly_flow_limit ?? -1;
  const flowsUsed = billing?.usage?.flows_analyzed ?? 0;
  const quotaPct = flowLimit > 0 ? Math.min(100, Math.round((flowsUsed / flowLimit) * 100)) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Security Overview</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Dataset-based IoMT cybersecurity posture ({data?.dataset_name || "No dataset loaded"})
          </p>
        </div>
        <Badge variant={evalSum ? "success" : "warning"}>
          <ShieldCheck className="h-3.5 w-3.5" />
          {data?.system_status}
        </Badge>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Total Dataset Flows"
          value={formatNumber(totalRows)}
          subtext={`${formatNumber(normalRows)} Normal • ${formatNumber(maliciousRows)} Malicious`}
          icon={Database}
        />
        <MetricCard
          label="Attack Categories"
          value={Object.keys(catDist).filter((k) => !["normal", "benign"].includes(k.toLowerCase())).length}
          subtext="Recon, DoS, DDoS, MQTT, Spoofing"
          icon={ShieldAlert}
          accentColor="#F97316"
        />
        <MetricCard
          label="Champion Binary Model"
          value={evalSum?.best_binary_model || "Pending"}
          subtext={
            bestModelRow
              ? `Acc ${(bestModelRow.accuracy * 100).toFixed(2)}% • Macro-F1 ${bestModelRow.f1_macro.toFixed(4)}`
              : "Train models to view metrics"
          }
          icon={Cpu}
          accentColor="var(--accent-primary)"
        />
        <MetricCard
          label="Monthly Flow Quota"
          value={flowLimit < 0 ? `${formatNumber(flowsUsed)} / ∞` : `${formatNumber(flowsUsed)} / ${formatNumber(flowLimit)}`}
          subtext={`${billing?.plan_name || "Pro"} Plan (${billing?.disclaimer || "Simulated"})`}
          icon={Activity}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <div>
              <h2 className="text-sm font-semibold">Traffic Overview Across Dataset Segments</h2>
              <p className="text-xs text-[var(--text-muted)]">Normal vs malicious flow distribution across 10 index windows</p>
            </div>
          </CardHeader>
          <CardContent>
            <EChartBox option={segmentOption} height={290} />
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <div>
              <h2 className="text-sm font-semibold">Attack &amp; Traffic Category Distribution</h2>
              <p className="text-xs text-[var(--text-muted)]">Ground-truth proportions in active CICIoMT2024 subset</p>
            </div>
          </CardHeader>
          <CardContent>
            <EChartBox option={donutOption} height={290} />
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <h2 className="text-sm font-semibold">Binary Classifier Benchmark (Test Macro-F1)</h2>
          </CardHeader>
          <CardContent>
            <EChartBox option={modelBarOption} height={260} />
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <h2 className="text-sm font-semibold">Subscription &amp; Usage Metering</h2>
            <Badge variant="warning">Simulated Billing</Badge>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="flex justify-between text-xs mb-1.5">
                <span className="text-[var(--text-secondary)]">Flows Analyzed ({billing?.usage?.period_ym})</span>
                <span className="font-mono-tech font-semibold">
                  {flowLimit < 0 ? "Unlimited" : `${quotaPct}%`}
                </span>
              </div>
              <div className="h-2 w-full rounded-full bg-[var(--bg-surface-alt)] overflow-hidden">
                <div
                  className="h-full rounded-full bg-[var(--accent-primary)] transition-all"
                  style={{ width: `${flowLimit < 0 ? 15 : quotaPct}%` }}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-[var(--border-subtle)] p-3">
                <div className="text-[var(--text-muted)]">Replay Runs</div>
                <div className="font-mono-tech text-lg font-bold mt-0.5">
                  {billing?.usage?.replay_runs ?? 0}
                  {billing?.limits?.monthly_replay_limit > 0 ? ` / ${billing.limits.monthly_replay_limit}` : ""}
                </div>
              </div>
              <div className="rounded-lg border border-[var(--border-subtle)] p-3">
                <div className="text-[var(--text-muted)]">Reports Exported</div>
                <div className="font-mono-tech text-lg font-bold mt-0.5">
                  {billing?.usage?.reports_exported ?? 0}
                  {billing?.limits?.monthly_report_limit > 0 ? ` / ${billing.limits.monthly_report_limit}` : ""}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
