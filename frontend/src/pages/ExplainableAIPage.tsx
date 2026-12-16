import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Activity, Sparkles } from "lucide-react";
import type { EChartsOption } from "echarts";
import { api, extractApiError } from "@/lib/api";
import { EChartBox, useChartThemeTokens } from "@/components/charts/EChartBox";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  EmptyState,
  ErrorState,
  Skeleton,
} from "@/components/ui/Primitives";

export function ExplainableAIPage() {
  const ct = useChartThemeTokens();
  const [recIdx, setRecIdx] = useState(0);
  const [localResult, setLocalResult] = useState<any>(null);
  const [localLoading, setLocalLoading] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["xai-global"],
    queryFn: async () => (await api.get("/xai/global")).data,
  });

  async function explainRecord() {
    setLocalLoading(true);
    setLocalError(null);
    try {
      const { data: res } = await api.post("/xai/local", { record_index: recIdx });
      setLocalResult(res);
    } catch (err) {
      setLocalError(extractApiError(err));
    } finally {
      setLocalLoading(false);
    }
  }

  if (isLoading) return <Skeleton className="h-96 w-full" />;
  if (error) return <ErrorState message={extractApiError(error)} onRetry={() => refetch()} />;

  const globalList = (data?.shap_summary?.feature_importance || []).slice(0, 12).reverse();
  const globalOption: EChartsOption = {
    tooltip: { trigger: "axis", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    grid: { left: 165, right: 20, top: 16, bottom: 28 },
    xAxis: { type: "value", axisLabel: { color: ct.textColor }, splitLine: { lineStyle: { color: ct.gridColor } } },
    yAxis: {
      type: "category",
      data: globalList.map((f: { feature: string }) => f.feature),
      axisLabel: { color: ct.textColor, fontSize: 11 },
    },
    series: [
      {
        type: "bar",
        itemStyle: { color: ct.accent, borderRadius: [0, 4, 4, 0] },
        data: globalList.map((f: { mean_abs_shap: number }) => f.mean_abs_shap),
      },
    ],
  };

  const localContribs = (localResult?.explanation?.contributions || []).slice(0, 10).reverse();
  const localOption: EChartsOption = {
    tooltip: { trigger: "axis", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    grid: { left: 165, right: 20, top: 16, bottom: 28 },
    xAxis: { type: "value", axisLabel: { color: ct.textColor }, splitLine: { lineStyle: { color: ct.gridColor } } },
    yAxis: {
      type: "category",
      data: localContribs.map((c: { feature: string }) => c.feature),
      axisLabel: { color: ct.textColor, fontSize: 11 },
    },
    series: [
      {
        type: "bar",
        data: localContribs.map((c: { shap_value: number }) => ({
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
          <h1 className="text-2xl font-bold tracking-tight">Explainable AI (SHAP Interpretability)</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            {data?.note}
          </p>
        </div>
        <Badge variant="accent">Model: {data?.best_binary_model || "XGBoost"}</Badge>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-[var(--accent-primary)]" />
            <h2 className="text-sm font-semibold">
              Global Feature Importance (Computed over {data?.shap_summary?.samples_explained || 0} test flows)
            </h2>
          </div>
        </CardHeader>
        <CardContent>
          <EChartBox option={globalOption} height={340} />
        </CardContent>
      </Card>

      <Card className="p-5 space-y-4">
        <h2 className="text-base font-semibold">Individual Record Attribution</h2>
        {data?.available_prediction_records === 0 ? (
          <EmptyState
            title="No Prediction Batch in Session"
            description="Run a Held-Out Demo or Batch CSV Prediction in Threat Prediction first, then return here to inspect per-record SHAP values."
          />
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Record Index (0 – {data.available_prediction_records - 1})
                </label>
                <input
                  type="number"
                  min={0}
                  max={data.available_prediction_records - 1}
                  value={recIdx}
                  onChange={(e) => setRecIdx(Number(e.target.value))}
                  className="font-mono-tech w-36 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-sm"
                />
              </div>
              <Button onClick={explainRecord} disabled={localLoading}>
                <Sparkles className="h-4 w-4" />
                {localLoading ? "Computing SHAP..." : "Explain Selected Record"}
              </Button>
            </div>

            {localError && <ErrorState message={localError} />}

            {localResult && (
              <div className="space-y-3 pt-2">
                <div className="flex flex-wrap items-center gap-3 text-sm">
                  <span>
                    Record <strong>#{localResult.record_index}</strong> →{" "}
                    <strong>{localResult.prediction.Prediction}</strong> ({localResult.prediction.Attack_Category})
                  </span>
                  <Badge variant="default" className="font-mono-tech">
                    Risk Score: {localResult.prediction.Risk_Score}
                  </Badge>
                </div>
                <EChartBox option={localOption} height={300} />
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}
