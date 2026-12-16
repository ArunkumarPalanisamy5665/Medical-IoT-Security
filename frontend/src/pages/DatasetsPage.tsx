import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Database, Upload } from "lucide-react";
import { api, extractApiError } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  ErrorState,
  MetricCard,
  Skeleton,
} from "@/components/ui/Primitives";
import { formatNumber } from "@/lib/utils";

export function DatasetsPage() {
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const { data, isLoading, error: loadErr, refetch } = useQuery({
    queryKey: ["datasets-list"],
    queryFn: async () => (await api.get("/datasets")).data,
  });

  async function selectDataset(filename: string) {
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await api.post("/datasets/select", { filename });
      setMsg(`Activated dataset '${filename}'.`);
      qc.invalidateQueries({ queryKey: ["datasets-list"] });
      qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const { data: res } = await api.post("/datasets/upload", form);
      setMsg(`Uploaded and validated '${res.active_dataset}'.`);
      qc.invalidateQueries({ queryKey: ["datasets-list"] });
      qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  }

  if (isLoading) return <Skeleton className="h-96 w-full" />;
  if (loadErr) return <ErrorState message={extractApiError(loadErr)} onRetry={() => refetch()} />;

  const profile = data?.profile;
  const preview: Record<string, unknown>[] = data?.preview || [];
  const previewCols = preview.length > 0 ? Object.keys(preview[0]).slice(0, 8) : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dataset Management &amp; Profiling</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Admin-only dataset selection, CSV schema validation, and quality profiling.
          </p>
        </div>
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-[var(--accent-primary)] px-4 py-2 text-sm font-medium text-white hover:opacity-90">
          <Upload className="h-4 w-4" />
          Upload IoMT CSV
          <input type="file" accept=".csv" onChange={handleUpload} className="hidden" disabled={busy} />
        </label>
      </div>

      {error && <ErrorState message={error} />}
      {msg && (
        <Card className="p-3.5 border-emerald-500/30 bg-emerald-500/10 text-xs font-medium text-emerald-400">
          {msg}
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Active Dataset" value={data?.active_dataset || "None"} icon={Database} />
        <MetricCard label="Total Rows" value={formatNumber(profile?.row_count_total)} />
        <MetricCard label="Feature Columns" value={profile?.feature_columns?.length ?? 0} />
        <MetricCard label="Schema Type" value={profile?.schema_type || "—"} />
      </div>

      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold">Available Datasets in Storage</h2>
        </CardHeader>
        <CardContent className="space-y-2">
          {(data?.available_datasets || []).map((ds: { name: string; size_mb: number }) => {
            const isActive = ds.name === data?.active_dataset;
            return (
              <div
                key={ds.name}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[var(--border-subtle)] px-4 py-3"
              >
                <div className="flex items-center gap-2.5">
                  <span className="font-mono-tech text-sm font-semibold">{ds.name}</span>
                  <Badge variant="default">{ds.size_mb} MB</Badge>
                  {isActive && (
                    <Badge variant="success">
                      <CheckCircle2 className="h-3 w-3" /> Active
                    </Badge>
                  )}
                </div>
                {!isActive && (
                  <Button size="sm" variant="outline" onClick={() => selectDataset(ds.name)} disabled={busy}>
                    Activate
                  </Button>
                )}
              </div>
            );
          })}
        </CardContent>
      </Card>

      {preview.length > 0 && (
        <Card className="overflow-hidden">
          <CardHeader>
            <h2 className="text-sm font-semibold">Dataset Preview (First 20 Rows, 8 Columns)</h2>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)]">
                <tr>
                  {previewCols.map((c) => (
                    <th key={c} className="px-3 py-2 whitespace-nowrap">{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {preview.map((row, idx) => (
                  <tr key={idx}>
                    {previewCols.map((c) => (
                      <td key={c} className="px-3 py-2 font-mono-tech whitespace-nowrap">
                        {String(row[c] ?? "")}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
