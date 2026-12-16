import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Sliders } from "lucide-react";
import { api, extractApiError } from "@/lib/api";
import { Badge, Button, Card, ErrorState, MetricCard } from "@/components/ui/Primitives";
import { formatNumber } from "@/lib/utils";

export function PreprocessingPage() {
  const qc = useQueryClient();
  const [removeDups, setRemoveDups] = useState(true);
  const [maxFeatures, setMaxFeatures] = useState(40);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);

  async function runPreprocessing(e: React.FormEvent) {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const { data } = await api.post("/preprocessing/run", {
        remove_duplicates: removeDups,
        max_features: maxFeatures,
      });
      setResult(data);
      qc.invalidateQueries({ queryKey: ["predict-schema"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setRunning(false);
    }
  }

  const sum = result?.summary;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Data Preprocessing &amp; Feature Selection</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Leakage-free pipeline: 70/15/15 stratified split is executed BEFORE imputation, RobustScaler, encoding, and SelectKBest.
        </p>
      </div>

      {error && <ErrorState message={error} />}

      <Card className="p-6">
        <form onSubmit={runPreprocessing} className="space-y-5">
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <label className="flex items-center gap-3 rounded-lg border border-[var(--border-subtle)] p-4 cursor-pointer">
              <input
                type="checkbox"
                checked={removeDups}
                onChange={(e) => setRemoveDups(e.target.checked)}
                className="h-4 w-4 accent-[var(--accent-primary)]"
              />
              <div>
                <div className="text-sm font-semibold">Remove Exact Duplicate Rows</div>
                <div className="text-xs text-[var(--text-muted)]">Deduplicates prior to train/val/test split</div>
              </div>
            </label>

            <div className="rounded-lg border border-[var(--border-subtle)] p-4">
              <div className="flex justify-between text-sm font-semibold mb-2">
                <span>Selected Features (k)</span>
                <span className="font-mono-tech text-[var(--accent-primary)]">{maxFeatures}</span>
              </div>
              <input
                type="range"
                min={10}
                max={79}
                value={maxFeatures}
                onChange={(e) => setMaxFeatures(Number(e.target.value))}
                className="w-full accent-[var(--accent-primary)]"
              />
            </div>
          </div>

          <Button type="submit" disabled={running}>
            <Sliders className="h-4 w-4" />
            {running ? "Running Pipeline..." : "Run Leakage-Free Preprocessing Pipeline"}
          </Button>
        </form>
      </Card>

      {sum && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard label="Raw Rows" value={formatNumber(sum.total_rows_before_dedup)} />
            <MetricCard label="Duplicates Removed" value={formatNumber(sum.duplicates_removed)} />
            <MetricCard label="Net Clean Rows" value={formatNumber(sum.total_rows_after_dedup)} />
            <MetricCard
              label="Train / Val / Test"
              value={`${formatNumber(sum.train_rows)} / ${formatNumber(sum.val_rows)} / ${formatNumber(sum.test_rows)}`}
            />
          </div>

          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">
              Selected Features ({sum.selected_features?.length || 0})
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {(sum.selected_features || []).map((f: string) => (
                <Badge key={f} variant="default" className="font-mono-tech">{f}</Badge>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
