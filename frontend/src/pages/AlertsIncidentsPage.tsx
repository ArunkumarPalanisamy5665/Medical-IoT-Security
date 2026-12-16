import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertOctagon, ClipboardCheck, Info, Search } from "lucide-react";
import { api, extractApiError } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorState,
  RiskBadge,
  Skeleton,
} from "@/components/ui/Primitives";

export function AlertsIncidentsPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"alerts" | "incidents">("alerts");
  const [severity, setSeverity] = useState("All");
  const [search, setSearch] = useState("");
  const [selectedAlert, setSelectedAlert] = useState<any>(null);
  const [selectedIncident, setSelectedIncident] = useState<any>(null);
  const [incTitle, setIncTitle] = useState("");
  const [incNote, setIncNote] = useState("");
  const [updateStatus, setUpdateStatus] = useState("Investigating");
  const [updateNote, setUpdateNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const { data: alertsData, isLoading: alertsLoading } = useQuery({
    queryKey: ["persistent-alerts", severity, search],
    queryFn: async () =>
      (await api.get(`/alerts?severity=${encodeURIComponent(severity)}&search=${encodeURIComponent(search)}&limit=100`)).data,
  });

  const { data: incData, isLoading: incLoading } = useQuery({
    queryKey: ["persistent-incidents"],
    queryFn: async () => (await api.get("/incidents")).data,
  });

  async function handleCreateIncident(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedAlert) return;
    setError(null);
    setMsg(null);
    try {
      const { data } = await api.post("/incidents", {
        alert_id: selectedAlert.id,
        title: incTitle || `Investigate ${selectedAlert.predicted_category} (${selectedAlert.event_id})`,
        note: incNote,
      });
      setMsg(`Incident #${data.incident.id} created (Status: Detected).`);
      setSelectedIncident(data.incident);
      setIncTitle("");
      setIncNote("");
      setTab("incidents");
      qc.invalidateQueries({ queryKey: ["persistent-incidents"] });
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function openIncident(id: number) {
    try {
      const { data } = await api.get(`/incidents/${id}`);
      setSelectedIncident(data.incident);
      setUpdateStatus(data.incident.status);
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function handleUpdateIncident(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedIncident) return;
    setError(null);
    setMsg(null);
    try {
      const { data } = await api.patch(`/incidents/${selectedIncident.id}`, {
        status: updateStatus,
        note: updateNote,
      });
      setSelectedIncident(data.incident);
      setUpdateNote("");
      setMsg(`Incident #${data.incident.id} updated to ${data.incident.status}.`);
      qc.invalidateQueries({ queryKey: ["persistent-incidents"] });
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  const alerts: any[] = alertsData?.alerts || [];
  const incidents: any[] = incData?.incidents || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Threat Alerts &amp; Incident Management</h1>
          <p className="text-xs text-[var(--text-secondary)]">
            Persistent SQLite alerts auto-generated from malicious detections and full SOC investigation lifecycle.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant={tab === "alerts" ? "primary" : "outline"} size="sm" onClick={() => setTab("alerts")}>
            <AlertOctagon className="h-3.5 w-3.5" /> Threat Alerts ({alertsData?.total ?? 0})
          </Button>
          <Button variant={tab === "incidents" ? "primary" : "outline"} size="sm" onClick={() => setTab("incidents")}>
            <ClipboardCheck className="h-3.5 w-3.5" /> Incidents ({incidents.length})
          </Button>
        </div>
      </div>

      <Card className="p-3 border-sky-500/30 bg-sky-500/10 flex items-center gap-2 text-xs text-sky-400">
        <Info className="h-4 w-4 shrink-0" />
        <span>
          Incident resolution represents an administrative investigation status, not confirmation that a physical network attack has been blocked.
        </span>
      </Card>

      {error && <ErrorState message={error} />}
      {msg && (
        <Card className="p-3 border-emerald-500/30 bg-emerald-500/10 text-xs font-medium text-emerald-400">
          {msg}
        </Card>
      )}

      {tab === "alerts" ? (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <Card className="lg:col-span-7 overflow-hidden">
            <CardHeader className="flex-wrap gap-2">
              <div className="relative flex-1 min-w-[180px]">
                <Search className="h-3.5 w-3.5 absolute left-2.5 top-2 text-[var(--text-muted)]" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search event ID or category..."
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] pl-8 pr-3 py-1 text-xs"
                />
              </div>
              <div className="flex gap-1">
                {["All", "Critical", "High", "Medium", "Low"].map((s) => (
                  <Button key={s} size="sm" variant={severity === s ? "primary" : "outline"} onClick={() => setSeverity(s)}>
                    {s}
                  </Button>
                ))}
              </div>
            </CardHeader>

            {alertsLoading ? (
              <Skeleton className="h-64 m-4" />
            ) : alerts.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No Threat Alerts Yet"
                  description="Run a malicious Dataset Replay or Batch Prediction to automatically generate persistent threat alerts."
                />
              </div>
            ) : (
              <div className="overflow-x-auto max-h-[420px]">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)] sticky top-0">
                    <tr>
                      <th className="px-3 py-2">Event ID</th>
                      <th className="px-3 py-2">Category</th>
                      <th className="px-3 py-2">Score</th>
                      <th className="px-3 py-2">Severity</th>
                      <th className="px-3 py-2">Model</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {alerts.map((a) => (
                      <tr
                        key={a.id}
                        onClick={() => {
                          setSelectedAlert(a);
                          setIncTitle(`Investigate ${a.predicted_category} (${a.event_id})`);
                        }}
                        className={`cursor-pointer hover:bg-[var(--bg-surface-alt)] ${
                          selectedAlert?.id === a.id ? "bg-[var(--accent-primary)]/10" : ""
                        }`}
                      >
                        <td className="px-3 py-2 font-mono-tech text-[11px]">{a.event_id}</td>
                        <td className="px-3 py-2 font-semibold">{a.predicted_category}</td>
                        <td className="px-3 py-2 font-mono-tech">{a.risk_score}</td>
                        <td className="px-3 py-2"><RiskBadge level={a.severity} /></td>
                        <td className="px-3 py-2 text-[var(--text-muted)]">{a.model_version}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card className="lg:col-span-5 p-5 space-y-4">
            <h2 className="text-sm font-semibold">Alert Details &amp; Escalate to Incident</h2>
            {selectedAlert ? (
              <div className="space-y-4 text-xs">
                <div className="flex justify-between items-center">
                  <span className="font-mono-tech font-bold">{selectedAlert.event_id}</span>
                  <RiskBadge level={selectedAlert.severity} />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded bg-[var(--bg-surface-alt)] p-2.5">
                    <div className="text-[var(--text-muted)]">Predicted</div>
                    <div className="font-semibold">{selectedAlert.predicted_category}</div>
                  </div>
                  <div className="rounded bg-[var(--bg-surface-alt)] p-2.5">
                    <div className="text-[var(--text-muted)]">Confidence / Risk</div>
                    <div className="font-mono-tech font-semibold">{selectedAlert.confidence}% / {selectedAlert.risk_score}</div>
                  </div>
                </div>
                <form onSubmit={handleCreateIncident} className="space-y-3 border-t border-[var(--border-subtle)] pt-3">
                  <input
                    type="text"
                    required
                    value={incTitle}
                    onChange={(e) => setIncTitle(e.target.value)}
                    placeholder="Incident Title"
                    className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
                  />
                  <textarea
                    rows={2}
                    value={incNote}
                    onChange={(e) => setIncNote(e.target.value)}
                    placeholder="Initial triage notes..."
                    className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
                  />
                  <Button type="submit" size="sm" className="w-full">
                    Create Incident
                  </Button>
                </form>
              </div>
            ) : (
              <p className="text-xs text-[var(--text-muted)]">Select an alert from the table to inspect details or create an incident.</p>
            )}
          </Card>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <Card className="lg:col-span-6 overflow-hidden">
            <CardHeader>
              <h2 className="text-sm font-semibold">Incident Queue</h2>
            </CardHeader>
            {incLoading ? (
              <Skeleton className="h-64 m-4" />
            ) : incidents.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No Incidents Created"
                  description="Select a Threat Alert and click Create Incident to begin an investigation."
                />
              </div>
            ) : (
              <div className="divide-y divide-[var(--border-subtle)] max-h-[420px] overflow-y-auto">
                {incidents.map((inc) => (
                  <div
                    key={inc.id}
                    onClick={() => openIncident(inc.id)}
                    className={`p-4 cursor-pointer hover:bg-[var(--bg-surface-alt)] ${
                      selectedIncident?.id === inc.id ? "bg-[var(--accent-primary)]/10" : ""
                    }`}
                  >
                    <div className="flex justify-between items-center gap-2">
                      <span className="text-xs font-bold">#{inc.id} • {inc.title}</span>
                      <Badge variant={inc.status === "Resolved" ? "success" : "warning"}>{inc.status}</Badge>
                    </div>
                    <div className="text-[11px] text-[var(--text-muted)] mt-1 flex gap-3">
                      <span>Assigned: {inc.assigned_to}</span>
                      <span>Severity: {inc.severity}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="lg:col-span-6 p-5 space-y-4">
            <h2 className="text-sm font-semibold">Incident Investigation &amp; Lifecycle</h2>
            {selectedIncident ? (
              <div className="space-y-4 text-xs">
                <div className="flex justify-between items-center">
                  <span className="font-bold text-sm">#{selectedIncident.id} — {selectedIncident.title}</span>
                  <Badge variant={selectedIncident.status === "Resolved" ? "success" : "accent"}>{selectedIncident.status}</Badge>
                </div>

                <form onSubmit={handleUpdateIncident} className="space-y-3">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-[11px] text-[var(--text-muted)] mb-1">Lifecycle Status</label>
                      <select
                        value={updateStatus}
                        onChange={(e) => setUpdateStatus(e.target.value)}
                        className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-1.5 text-xs"
                      >
                        {["Detected", "Acknowledged", "Investigating", "Resolved"].map((s) => (
                          <option key={s} value={s}>{s}</option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <textarea
                    rows={2}
                    value={updateNote}
                    onChange={(e) => setUpdateNote(e.target.value)}
                    placeholder="Add investigation note..."
                    className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
                  />
                  <Button type="submit" size="sm">Update Incident Status</Button>
                </form>

                {selectedIncident.history?.length > 0 && (
                  <div className="border-t border-[var(--border-subtle)] pt-3 space-y-1.5">
                    <div className="font-semibold text-[11px] uppercase text-[var(--text-muted)]">Status History</div>
                    {selectedIncident.history.map((h: any) => (
                      <div key={h.id} className="flex justify-between text-[11px] border-b border-[var(--border-subtle)] py-1">
                        <span>
                          <strong>{h.changed_by}</strong>: {h.from_status || "New"} → <strong>{h.to_status}</strong> ({h.note})
                        </span>
                        <span className="font-mono-tech text-[var(--text-muted)]">{String(h.changed_at).slice(0, 19)}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-[var(--text-muted)]">Select an incident to update status and review audit history.</p>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
