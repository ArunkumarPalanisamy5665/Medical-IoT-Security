import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { api, extractApiError } from "@/lib/api";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  ErrorState,
  Skeleton,
} from "@/components/ui/Primitives";
import { triggerBlobDownload } from "@/lib/utils";

export function ReportsPage() {
  const qc = useQueryClient();
  const [downloading, setDownloading] = useState<"csv" | "pdf" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const { data, isLoading, error: evalErr } = useQuery({
    queryKey: ["model-evaluation"],
    queryFn: async () => (await api.get("/models/evaluation")).data,
  });

  async function downloadReport(kind: "csv" | "pdf") {
    setDownloading(kind);
    setError(null);
    setSuccessMsg(null);
    try {
      const res = await api.get(`/reports/export/${kind}`, { responseType: "blob" });
      triggerBlobDownload(
        res.data,
        kind === "csv" ? "iomt_security_assessment.csv" : "iomt_security_assessment_report.pdf"
      );
      setSuccessMsg(`${kind.toUpperCase()} security report downloaded and metered.`);
      qc.invalidateQueries({ queryKey: ["billing-status"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setDownloading(null);
    }
  }

  if (isLoading) return <Skeleton className="h-72 w-full" />;
  if (evalErr) return <ErrorState message={extractApiError(evalErr)} />;

  const binMetrics = data?.summary?.binary_metrics || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Security Assessment Reports</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Generate and download formula-safe CSV metrics and formatted PDF cybersecurity assessment reports.
        </p>
      </div>

      {error && <ErrorState message={error} />}
      {successMsg && (
        <Card className="p-3.5 border-emerald-500/30 bg-emerald-500/10 text-xs font-medium text-emerald-400">
          {successMsg}
        </Card>
      )}

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <Card className="p-6 flex flex-col justify-between gap-4">
          <div className="space-y-2">
            <div className="flex items-center gap-2 text-[var(--accent-primary)]">
              <FileSpreadsheet className="h-5 w-5" />
              <h2 className="text-base font-semibold">CSV Evaluation &amp; Metrics Export</h2>
            </div>
            <p className="text-sm text-[var(--text-secondary)]">
              Exports Binary &amp; Multiclass model comparison tables (Accuracy, Macro-F1, FPR, FNR, ROC-AUC, Latency) with spreadsheet formula-injection protection.
            </p>
          </div>
          <Button onClick={() => downloadReport("csv")} disabled={downloading !== null || !data?.available}>
            <Download className="h-4 w-4" />
            {downloading === "csv" ? "Generating CSV..." : "Download CSV Assessment Report"}
          </Button>
        </Card>

        <Card className="p-6 flex flex-col justify-between gap-4">
          <div className="space-y-2">
            <div className="flex items-center gap-2 text-[var(--accent-secondary)]">
              <FileText className="h-5 w-5" />
              <h2 className="text-base font-semibold">Formatted PDF Security Report</h2>
            </div>
            <p className="text-sm text-[var(--text-secondary)]">
              Generates an executive PDF summarizing CICIoMT2024 provenance, test-split benchmarks, SHAP top features, and non-clinical cybersecurity disclaimers.
            </p>
          </div>
          <Button variant="secondary" onClick={() => downloadReport("pdf")} disabled={downloading !== null || !data?.available}>
            <Download className="h-4 w-4" />
            {downloading === "pdf" ? "Generating PDF..." : "Download PDF Security Report"}
          </Button>
        </Card>
      </div>

      <Card className="overflow-hidden">
        <CardHeader>
          <h2 className="text-sm font-semibold">Preview: Binary Evaluation Summary</h2>
        </CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)]">
              <tr>
                <th className="px-4 py-2.5">Model</th>
                <th className="px-4 py-2.5">Test Accuracy</th>
                <th className="px-4 py-2.5">Test Macro-F1</th>
                <th className="px-4 py-2.5">FPR</th>
                <th className="px-4 py-2.5">FNR</th>
                <th className="px-4 py-2.5">ROC-AUC</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {Object.entries(binMetrics).map(([name, splits]: [string, any]) => {
                const t = splits.test || {};
                return (
                  <tr key={name}>
                    <td className="px-4 py-2.5 font-semibold">{name}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.accuracy?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.f1_macro?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.fpr?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.fnr?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 font-mono-tech">{t.roc_auc?.toFixed(4)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
