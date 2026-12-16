import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Cpu, Play, Star } from "lucide-react";
import type { EChartsOption } from "echarts";
import { api, extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { EChartBox, useChartThemeTokens } from "@/components/charts/EChartBox";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  ErrorState,
  Skeleton,
} from "@/components/ui/Primitives";

export function ModelsPage() {
  const ct = useChartThemeTokens();
  const qc = useQueryClient();
  const canTrain = useAuthStore((s) => s.hasPermission("train_models"));
  const [taskTab, setTaskTab] = useState<"binary" | "multiclass">("binary");
  const [selectedAlg, setSelectedAlg] = useState<string>("");
  const [jobId, setJobId] = useState<string | null>(null);
  const [trainError, setTrainError] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["model-evaluation"],
    queryFn: async () => (await api.get("/models/evaluation")).data,
  });

  const { data: jobStatus } = useQuery({
    queryKey: ["train-job", jobId],
    queryFn: async () => (await api.get(`/models/jobs/${jobId}`)).data,
    enabled: Boolean(jobId),
    refetchInterval: (q) => (q.state.data?.status === "running" ? 1500 : false),
  });

  async function triggerTraining() {
    setTrainError(null);
    try {
      const { data: job } = await api.post("/models/train", {
        model_names: data?.supported_models || ["Logistic Regression", "Decision Tree", "Random Forest", "XGBoost"],
        calibrate_probabilities: true,
        max_features: 40,
      });
      setJobId(job.job_id);
      setTimeout(() => {
        qc.invalidateQueries({ queryKey: ["model-evaluation"] });
        qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
      }, 4000);
    } catch (err) {
      setTrainError(extractApiError(err));
    }
  }

  if (isLoading) return <Skeleton className="h-96 w-full" />;
  if (error) return <ErrorState message={extractApiError(error)} onRetry={() => refetch()} />;

  const summary = data?.summary;
  const taskKey = taskTab === "binary" ? "binary_metrics" : "multiclass_metrics";
  const bestName = taskTab === "binary" ? summary?.best_binary_model : summary?.best_multiclass_model;
  const metricsMap: Record<string, any> = summary?.[taskKey] || {};
  const modelNames = Object.keys(metricsMap);
  const activeAlg = selectedAlg && metricsMap[selectedAlg] ? selectedAlg : bestName || modelNames[0] || "";
  const cm: number[][] = metricsMap[activeAlg]?.test?.confusion_matrix || [];
  const classNames: string[] = metricsMap[activeAlg]?.test?.class_names || [];

  const barOption: EChartsOption = {
    tooltip: { trigger: "axis", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    legend: { top: 0, textStyle: { color: ct.textColor } },
    grid: { left: 45, right: 20, top: 36, bottom: 28 },
    xAxis: { type: "category", data: modelNames, axisLabel: { color: ct.textColor, fontSize: 11 } },
    yAxis: { type: "value", min: 0, max: 1, axisLabel: { color: ct.textColor }, splitLine: { lineStyle: { color: ct.gridColor } } },
    series: [
      { name: "Accuracy", type: "bar", itemStyle: { color: ct.accent }, data: modelNames.map((m) => metricsMap[m]?.test?.accuracy ?? 0) },
      { name: "Macro-F1", type: "bar", itemStyle: { color: ct.secondary }, data: modelNames.map((m) => metricsMap[m]?.test?.f1_macro ?? 0) },
      { name: "ROC-AUC", type: "bar", itemStyle: { color: "#10B981" }, data: modelNames.map((m) => metricsMap[m]?.test?.roc_auc ?? 0) },
    ],
  };

  const cmData: [number, number, number][] = [];
  for (let r = 0; r < cm.length; r++) {
    for (let c = 0; c < (cm[r]?.length || 0); c++) {
      cmData.push([c, r, cm[r][c]]);
    }
  }
  const cmMax = Math.max(1, ...cmData.map((d) => d[2]));

  const cmOption: EChartsOption = {
    tooltip: { position: "top", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    grid: { left: 80, right: 20, top: 20, bottom: 55 },
    xAxis: { type: "category", data: classNames, axisLabel: { color: ct.textColor, rotate: 20, fontSize: 10 } },
    yAxis: { type: "category", data: classNames, axisLabel: { color: ct.textColor, fontSize: 10 }, inverse: true },
    visualMap: { min: 0, max: cmMax, show: false, inRange: { color: ["#0F172A", "#0284C7", "#38BDF8"] } },
    series: [
      {
        type: "heatmap",
        data: cmData,
        label: { show: true, color: "#FFFFFF", fontSize: 11 },
      },
    ],
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Model Training &amp; Independent Evaluation</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Standalone Binary &amp; 6-Class evaluation on held-out Test split ({summary?.preprocessing_summary?.test_rows || 0} flows).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant={taskTab === "binary" ? "primary" : "outline"} size="sm" onClick={() => setTaskTab("binary")}>
            Binary (Normal vs Malicious)
          </Button>
          <Button variant={taskTab === "multiclass" ? "primary" : "outline"} size="sm" onClick={() => setTaskTab("multiclass")}>
            Multiclass (6 Categories)
          </Button>
          {canTrain ? (
            <Button variant="secondary" size="sm" onClick={triggerTraining} disabled={jobStatus?.status === "running"}>
              <Play className="h-3.5 w-3.5" />
              {jobStatus?.status === "running" ? "Training..." : "Retrain All Models"}
            </Button>
          ) : (
            <Badge variant="default">Read-Only Analyst View</Badge>
          )}
        </div>
      </div>

      {trainError && <ErrorState message={trainError} />}

      {jobStatus && (
        <Card className="p-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 text-sm">
            <Cpu className="h-4 w-4 text-[var(--accent-primary)]" />
            <span>
              <strong>Training Job:</strong> {jobStatus.message} ({Math.round((jobStatus.progress || 0) * 100)}%)
            </span>
          </div>
          <Badge variant={jobStatus.status === "completed" ? "success" : jobStatus.status === "failed" ? "danger" : "accent"}>
            {jobStatus.status}
          </Badge>
        </Card>
      )}

      <Card className="overflow-hidden">
        <CardHeader>
          <h2 className="text-sm font-semibold">
            {taskTab === "binary" ? "Binary Classification Benchmark" : "Standalone Multiclass Benchmark"}
          </h2>
          <Badge variant="accent">Best: {bestName}</Badge>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)]">
              <tr>
                <th className="px-4 py-2.5">Model</th>
                <th className="px-4 py-2.5">Accuracy</th>
                <th className="px-4 py-2.5">Precision (Macro)</th>
                <th className="px-4 py-2.5">Recall (Macro)</th>
                <th className="px-4 py-2.5">Macro F1</th>
                <th className="px-4 py-2.5">FPR</th>
                <th className="px-4 py-2.5">FNR</th>
                <th className="px-4 py-2.5">ROC-AUC</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {modelNames.map((name) => {
                const t = metricsMap[name]?.test || {};
                const isBest = name === bestName;
                return (
                  <tr
                    key={name}
                    onClick={() => setSelectedAlg(name)}
                    className={`cursor-pointer hover:bg-[var(--bg-surface-alt)]/60 ${isBest ? "bg-[var(--accent-primary)]/5" : ""}`}
                  >
                    <td className="px-4 py-2.5 font-semibold flex items-center gap-1.5">
                      {name}
                      {isBest && <Star className="h-3.5 w-3.5 text-amber-400 fill-amber-400" />}
                    </td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.accuracy?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.precision_macro?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.recall_macro?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech font-bold">{t.f1_macro?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.fpr?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.fnr?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.roc_auc?.toFixed(4)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <h2 className="text-sm font-semibold">Model Metric Comparison</h2>
          </CardHeader>
          <CardContent>
            <EChartBox option={barOption} height={300} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <h2 className="text-sm font-semibold">Confusion Matrix — {activeAlg}</h2>
          </CardHeader>
          <CardContent>
            <EChartBox option={cmOption} height={300} />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
