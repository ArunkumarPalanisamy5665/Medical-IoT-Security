import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSpreadsheet, Play, ShieldAlert, Upload } from "lucide-react";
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
  RiskBadge,
} from "@/components/ui/Primitives";
import { triggerBlobDownload } from "@/lib/utils";

interface PredictionRow {
  Record_Index: number;
  Prediction: string;
  Attack_Category: string;
  Confidence_Pct: number;
  Risk_Score: number;
  Risk_Level: string;
  Risk_Explanation: string;
  Top_Recommendation: string;
}

export function PredictionPage() {
  const ct = useChartThemeTokens();
  const qc = useQueryClient();
  const [tab, setTab] = useState<"batch" | "single">("batch");
  const [binModel, setBinModel] = useState<string>("");
  const [multiModel, setMultiModel] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);
  const [singleVals, setSingleVals] = useState<Record<string, number>>({});

  const { data: schema } = useQuery({
    queryKey: ["predict-schema"],
    queryFn: async () => (await api.get("/predict/schema")).data,
  });

  useEffect(() => {
    if (schema?.ready) {
      if (!binModel && schema.best_binary_model) setBinModel(schema.best_binary_model);
      if (!multiModel && schema.best_multiclass_model) setMultiModel(schema.best_multiclass_model);
      if (Object.keys(singleVals).length === 0 && schema.defaults) {
        setSingleVals(schema.defaults);
      }
    }
  }, [schema]);

  async function runDemoBatch() {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.post("/predict/demo", {
        binary_model: binModel || undefined,
        multiclass_model: multiModel || undefined,
        sample_size: 200,
      });
      setResult(data);
      qc.invalidateQueries({ queryKey: ["billing-status"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleCsvUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      if (binModel) form.append("binary_model", binModel);
      if (multiModel) form.append("multiclass_model", multiModel);
      const { data } = await api.post("/predict/batch", form);
      setResult(data);
      qc.invalidateQueries({ queryKey: ["billing-status"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleSingleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.post("/predict/single", {
        features: singleVals,
        binary_model: binModel || undefined,
        multiclass_model: multiModel || undefined,
      });
      setResult(data);
      qc.invalidateQueries({ queryKey: ["billing-status"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }

  async function exportCsv() {
    const res = await api.get("/predict/export-csv", { responseType: "blob" });
    triggerBlobDownload(res.data, "iomt_threat_predictions.csv");
  }

  const riskDist: Record<string, number> = result?.risk_distribution || {};
  const riskColors: Record<string, string> = {
    Low: "#10B981",
    Medium: "#F59E0B",
    High: "#F97316",
    Critical: "#EF4444",
  };
  const donutOption: EChartsOption = {
    tooltip: { trigger: "item", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.titleColor } },
    legend: { bottom: 0, textStyle: { color: ct.textColor } },
    series: [
      {
        type: "pie",
        radius: ["50%", "75%"],
        center: ["50%", "44%"],
        label: { show: false },
        data: Object.entries(riskDist).map(([name, value]) => ({
          name,
          value,
          itemStyle: { color: riskColors[name] || ct.accent },
        })),
      },
    ],
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Threat Prediction &amp; Risk Assessment</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Classify Normal vs Malicious traffic, identify attack categories, and compute 0–100 cybersecurity risk scores.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant={tab === "batch" ? "primary" : "outline"} size="sm" onClick={() => setTab("batch")}>
            Batch &amp; Demo
          </Button>
          <Button variant={tab === "single" ? "primary" : "outline"} size="sm" onClick={() => setTab("single")}>
            Single Record
          </Button>
        </div>
      </div>

      {/* Model Selectors */}
      <Card className="p-4 grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Binary Detection Model</label>
          <select
            value={binModel}
            onChange={(e) => setBinModel(e.target.value)}
            className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-sm"
          >
            {(schema?.binary_models || []).map((m: string) => (
              <option key={m} value={m}>{m}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Multiclass Attack Classifier</label>
          <select
            value={multiModel}
            onChange={(e) => setMultiModel(e.target.value)}
            className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-sm"
          >
            {(schema?.multiclass_models || []).map((m: string) => (
              <option key={m} value={m}>{m}</option>
            ))}
          </select>
        </div>
      </Card>

      {error && <ErrorState message={error} />}

      {tab === "batch" ? (
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={runDemoBatch} disabled={loading || !schema?.ready}>
              <Play className="h-4 w-4" />
              {loading ? "Running Inference..." : "Run Held-Out Demo Batch (200 Flows)"}
            </Button>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-4 py-2 text-sm font-medium hover:border-[var(--accent-primary)]">
              <Upload className="h-4 w-4" />
              Upload Unseen Flow CSV
              <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
            </label>
            {result?.predictions?.length > 0 && (
              <Button variant="outline" onClick={exportCsv}>
                <Download className="h-4 w-4" />
                Export CSV
              </Button>
            )}
          </div>
          <p className="text-xs text-[var(--text-muted)]">
            Model Confidence is a calibrated score, not a clinically or empirically validated attack probability.
          </p>
        </Card>
      ) : (
        <Card className="p-5">
          <form onSubmit={handleSingleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {(schema?.selected_features || []).map((feat: string) => (
                <div key={feat}>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1 truncate">{feat}</label>
                  <input
                    type="number"
                    step="any"
                    value={singleVals[feat] ?? 0}
                    onChange={(e) => setSingleVals((prev) => ({ ...prev, [feat]: Number(e.target.value) }))}
                    className="font-mono-tech w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-sm"
                  />
                </div>
              ))}
            </div>
            <Button type="submit" disabled={loading || !schema?.ready}>
              <ShieldAlert className="h-4 w-4" />
              {loading ? "Evaluating..." : "Predict & Assess Risk"}
            </Button>
          </form>
        </Card>
      )}

      {result && (
        <div className="space-y-6">
          {result.warnings?.length > 0 && (
            <Card className="p-4 border-amber-500/30 bg-amber-500/5 text-xs text-amber-400">
              {result.warnings.join(" ")}
            </Card>
          )}

          {result.risk_details && result.predictions?.[0] ? (
            <Card className="p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="text-lg font-bold">
                    {result.predictions[0].Prediction} ({result.predictions[0].Attack_Category})
                  </span>
                  <RiskBadge level={result.predictions[0].Risk_Level} />
                </div>
                <Badge variant="accent" className="font-mono-tech">
                  Risk Score: {result.predictions[0].Risk_Score} / 100
                </Badge>
              </div>
              <p className="text-sm text-[var(--text-secondary)]">{result.risk_details.explanation}</p>
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                  Defensive Recommendations
                </h4>
                <ul className="list-disc pl-5 space-y-1 text-sm">
                  {result.risk_details.recommendations.map((rec: string) => (
                    <li key={rec}>{rec}</li>
                  ))}
                </ul>
              </div>
            </Card>
          ) : (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <Card className="lg:col-span-8 overflow-hidden">
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <FileSpreadsheet className="h-4 w-4 text-[var(--accent-primary)]" />
                    <h2 className="text-sm font-semibold">
                      Predicted Flows ({result.total_records} total • {result.malicious_count} Malicious)
                    </h2>
                  </div>
                </CardHeader>
                <div className="overflow-x-auto max-h-96">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)] sticky top-0">
                      <tr>
                        <th className="px-4 py-2.5">#</th>
                        <th className="px-4 py-2.5">Prediction</th>
                        <th className="px-4 py-2.5">Category</th>
                        <th className="px-4 py-2.5">Confidence</th>
                        <th className="px-4 py-2.5">Risk Score</th>
                        <th className="px-4 py-2.5">Tier</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border-subtle)]">
                      {(result.predictions as PredictionRow[]).slice(0, 100).map((row) => (
                        <tr key={row.Record_Index} className="hover:bg-[var(--bg-surface-alt)]/60">
                          <td className="px-4 py-2 font-mono-tech">{row.Record_Index}</td>
                          <td className="px-4 py-2 font-medium">{row.Prediction}</td>
                          <td className="px-4 py-2">{row.Attack_Category}</td>
                          <td className="px-4 py-2 font-mono-tech">{row.Confidence_Pct}%</td>
                          <td className="px-4 py-2 font-mono-tech">{row.Risk_Score}</td>
                          <td className="px-4 py-2"><RiskBadge level={row.Risk_Level} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>

              <Card className="lg:col-span-4">
                <CardHeader>
                  <h2 className="text-sm font-semibold">Risk Tier Distribution</h2>
                </CardHeader>
                <CardContent>
                  <EChartBox option={donutOption} height={290} />
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
