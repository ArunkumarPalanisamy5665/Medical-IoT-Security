import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, KeyRound, Search, Shield, UserPlus } from "lucide-react";
import { api, extractApiError } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  ErrorState,
  Skeleton,
} from "@/components/ui/Primitives";
import { triggerBlobDownload } from "@/lib/utils";

interface UserRow {
  id: number;
  username: string;
  full_name: string;
  role: "admin" | "analyst";
  is_active: number;
  failed_attempts: number;
  locked_until: string | null;
  created_at: string;
}

export function UsersAuditPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"users" | "audit">("users");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  // Create user form
  const [newUser, setNewUser] = useState("");
  const [newName, setNewName] = useState("");
  const [newRole, setNewRole] = useState<"analyst" | "admin">("analyst");
  const [newPw, setNewPw] = useState("");

  // Password reset modal-like inline state
  const [resetTarget, setResetTarget] = useState<UserRow | null>(null);
  const [resetPw, setResetPw] = useState("");

  const { data: usersData, isLoading: usersLoading, error: usersErr } = useQuery({
    queryKey: ["admin-users"],
    queryFn: async () => (await api.get("/users")).data,
  });

  const { data: auditData, isLoading: auditLoading } = useQuery({
    queryKey: ["admin-audit"],
    queryFn: async () => (await api.get("/audit-logs?limit=300")).data,
    enabled: tab === "audit",
  });

  async function handleCreateUser(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      await api.post("/users", {
        username: newUser,
        full_name: newName,
        role: newRole,
        password: newPw,
      });
      setMsg(`Created user '${newUser}'.`);
      setNewUser("");
      setNewName("");
      setNewPw("");
      qc.invalidateQueries({ queryKey: ["admin-users"] });
      qc.invalidateQueries({ queryKey: ["admin-audit"] });
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function toggleActive(u: UserRow) {
    setError(null);
    setMsg(null);
    try {
      await api.patch(`/users/${u.id}`, { is_active: u.is_active !== 1 });
      setMsg(`${u.is_active === 1 ? "Deactivated" : "Activated"} '${u.username}'.`);
      qc.invalidateQueries({ queryKey: ["admin-users"] });
      qc.invalidateQueries({ queryKey: ["admin-audit"] });
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function toggleRole(u: UserRow) {
    setError(null);
    setMsg(null);
    const nextRole = u.role === "admin" ? "analyst" : "admin";
    try {
      await api.patch(`/users/${u.id}`, { role: nextRole });
      setMsg(`Updated '${u.username}' role to ${nextRole}.`);
      qc.invalidateQueries({ queryKey: ["admin-users"] });
      qc.invalidateQueries({ queryKey: ["admin-audit"] });
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function handleResetPw(e: React.FormEvent) {
    e.preventDefault();
    if (!resetTarget) return;
    setError(null);
    setMsg(null);
    try {
      await api.post(`/users/${resetTarget.id}/reset-password`, { new_password: resetPw });
      setMsg(`Password reset for '${resetTarget.username}' (existing sessions revoked).`);
      setResetTarget(null);
      setResetPw("");
      qc.invalidateQueries({ queryKey: ["admin-audit"] });
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function exportAuditCsv() {
    const res = await api.get("/audit-logs/export-csv", { responseType: "blob" });
    triggerBlobDownload(res.data, "iomt_security_audit_logs.csv");
  }

  if (usersLoading) return <Skeleton className="h-96 w-full" />;
  if (usersErr) return <ErrorState message={extractApiError(usersErr)} />;

  const users: UserRow[] = (usersData?.users || []).filter(
    (u: UserRow) =>
      u.username.toLowerCase().includes(search.toLowerCase()) ||
      u.full_name.toLowerCase().includes(search.toLowerCase())
  );

  const logs: any[] = (auditData?.logs || []).filter((l: any) => {
    const matchStatus = statusFilter === "ALL" || l.status === statusFilter;
    const matchQuery =
      !search ||
      String(l.username || "").toLowerCase().includes(search.toLowerCase()) ||
      String(l.action || "").toLowerCase().includes(search.toLowerCase()) ||
      String(l.resource || "").toLowerCase().includes(search.toLowerCase());
    return matchStatus && matchQuery;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">User Management &amp; Security Audit Logs</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Admin-only account lifecycle, role assignment, and immutable security audit trail.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant={tab === "users" ? "primary" : "outline"} size="sm" onClick={() => setTab("users")}>
            <Shield className="h-3.5 w-3.5" /> User Accounts
          </Button>
          <Button variant={tab === "audit" ? "primary" : "outline"} size="sm" onClick={() => setTab("audit")}>
            Audit Logs
          </Button>
        </div>
      </div>

      {error && <ErrorState message={error} />}
      {msg && (
        <Card className="p-3.5 border-emerald-500/30 bg-emerald-500/10 text-xs font-medium text-emerald-400">
          {msg}
        </Card>
      )}

      <div className="relative max-w-sm">
        <Search className="h-4 w-4 absolute left-3 top-2.5 text-[var(--text-muted)]" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={tab === "users" ? "Search username or name..." : "Search action, user, resource..."}
          className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] pl-9 pr-3 py-2 text-xs"
        />
      </div>

      {tab === "users" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-8 overflow-hidden">
            <CardHeader>
              <h2 className="text-sm font-semibold">Registered Accounts ({users.length})</h2>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)]">
                  <tr>
                    <th className="px-4 py-2.5">User</th>
                    <th className="px-4 py-2.5">Role</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="px-4 py-2.5">
                        <div className="font-semibold">{u.full_name}</div>
                        <div className="font-mono-tech text-[11px] text-[var(--text-muted)]">@{u.username}</div>
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant={u.role === "admin" ? "purple" : "accent"}>{u.role.toUpperCase()}</Badge>
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant={u.is_active === 1 ? "success" : "danger"}>
                          {u.is_active === 1 ? "Active" : "Deactivated"}
                        </Badge>
                      </td>
                      <td className="px-4 py-2.5">
                        <div className="flex flex-wrap gap-1.5">
                          <Button size="sm" variant="outline" onClick={() => toggleRole(u)}>
                            Switch Role
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => toggleActive(u)}>
                            {u.is_active === 1 ? "Deactivate" : "Activate"}
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setResetTarget(u)}>
                            <KeyRound className="h-3.5 w-3.5" /> Reset PW
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <div className="lg:col-span-4 space-y-4">
            <Card className="p-5">
              <h2 className="text-sm font-semibold mb-3 flex items-center gap-2">
                <UserPlus className="h-4 w-4 text-[var(--accent-primary)]" />
                Create User Account
              </h2>
              <form onSubmit={handleCreateUser} className="space-y-3">
                <input
                  type="text"
                  required
                  placeholder="Username (3-32 chars)"
                  value={newUser}
                  onChange={(e) => setNewUser(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
                />
                <input
                  type="text"
                  required
                  placeholder="Full Name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
                />
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value as "analyst" | "admin")}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
                >
                  <option value="analyst">Security Analyst</option>
                  <option value="admin">Administrator</option>
                </select>
                <input
                  type="password"
                  required
                  placeholder="Initial Password (min 8 chars)"
                  value={newPw}
                  onChange={(e) => setNewPw(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
                />
                <Button type="submit" className="w-full" size="sm">Create Account</Button>
              </form>
            </Card>

            {resetTarget && (
              <Card className="p-5 border-[var(--accent-primary)]/40">
                <h3 className="text-sm font-semibold mb-2">
                  Reset Password: @{resetTarget.username}
                </h3>
                <form onSubmit={handleResetPw} className="space-y-3">
                  <input
                    type="password"
                    required
                    placeholder="New Password (min 8 chars)"
                    value={resetPw}
                    onChange={(e) => setResetPw(e.target.value)}
                    className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3 py-2 text-xs"
                  />
                  <div className="flex gap-2">
                    <Button type="submit" size="sm">Confirm Reset</Button>
                    <Button type="button" variant="ghost" size="sm" onClick={() => setResetTarget(null)}>
                      Cancel
                    </Button>
                  </div>
                </form>
              </Card>
            )}
          </div>
        </div>
      ) : (
        <Card className="overflow-hidden">
          <CardHeader>
            <div className="flex flex-wrap items-center gap-2">
              {["ALL", "SUCCESS", "DENIED", "FAILED"].map((st) => (
                <Button
                  key={st}
                  size="sm"
                  variant={statusFilter === st ? "primary" : "outline"}
                  onClick={() => setStatusFilter(st)}
                >
                  {st}
                </Button>
              ))}
            </div>
            <Button size="sm" variant="outline" onClick={exportAuditCsv}>
              <Download className="h-3.5 w-3.5" /> Export CSV
            </Button>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto max-h-[460px]">
            {auditLoading ? (
              <Skeleton className="h-64 w-full m-4" />
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="bg-[var(--bg-surface-alt)] text-[var(--text-secondary)] sticky top-0">
                  <tr>
                    <th className="px-3 py-2">Timestamp</th>
                    <th className="px-3 py-2">User</th>
                    <th className="px-3 py-2">Action</th>
                    <th className="px-3 py-2">Resource</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {logs.slice(0, 150).map((l: any) => (
                    <tr key={l.id}>
                      <td className="px-3 py-2 font-mono-tech whitespace-nowrap">{String(l.timestamp).slice(0, 19)}</td>
                      <td className="px-3 py-2 font-mono-tech">{l.username || "—"}</td>
                      <td className="px-3 py-2 font-semibold">{l.action}</td>
                      <td className="px-3 py-2 font-mono-tech">{l.resource}</td>
                      <td className="px-3 py-2">
                        <Badge variant={l.status === "SUCCESS" ? "success" : l.status === "DENIED" ? "danger" : "warning"}>
                          {l.status}
                        </Badge>
                      </td>
                      <td className="px-3 py-2 text-[var(--text-secondary)]">{l.details}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
