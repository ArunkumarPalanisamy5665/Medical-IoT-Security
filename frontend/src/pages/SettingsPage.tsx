import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Info, Moon, Sun } from "lucide-react";
import { api, extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { useThemeStore } from "@/stores/themeStore";
import {
  Badge,
  Button,
  Card,
  ErrorState,
  Skeleton,
} from "@/components/ui/Primitives";
import { formatNumber } from "@/lib/utils";

export function SettingsPage() {
  const qc = useQueryClient();
  const { user, hasPermission } = useAuthStore();
  const { theme, setTheme } = useThemeStore();
  const canManage = hasPermission("manage_users");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const { data: billing, isLoading } = useQuery({
    queryKey: ["billing-status"],
    queryFn: async () => (await api.get("/billing/status")).data,
  });

  const { data: plansData } = useQuery({
    queryKey: ["public-plans"],
    queryFn: async () => (await api.get("/billing/plans")).data,
  });

  async function switchPlan(planTier: string) {
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await api.post("/billing/plan", { plan_tier: planTier });
      setMsg(`Switched simulated subscription plan to '${planTier.toUpperCase()}'.`);
      qc.invalidateQueries({ queryKey: ["billing-status"] });
      qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings &amp; Subscription Management</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Manage appearance, session security details, and simulated SaaS plan quotas.
        </p>
      </div>

      {error && <ErrorState message={error} />}
      {msg && (
        <Card className="p-3.5 border-emerald-500/30 bg-emerald-500/10 text-xs font-medium text-emerald-400">
          {msg}
        </Card>
      )}

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold">User Profile &amp; Session</h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-[var(--text-secondary)]">Full Name</span>
              <span className="font-medium">{user?.full_name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[var(--text-secondary)]">Username</span>
              <span className="font-mono-tech">@{user?.username}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[var(--text-secondary)]">Role</span>
              <Badge variant={user?.role === "admin" ? "purple" : "accent"}>
                {user?.role?.toUpperCase()}
              </Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-[var(--text-secondary)]">Session Security</span>
              <span className="text-xs text-emerald-400 font-medium">HttpOnly Cookie + CSRF</span>
            </div>
          </div>
        </Card>

        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold">Theme Preference</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Switch between Obsidian Dark (default) and Slate Light. Persisted across sessions.
          </p>
          <div className="flex gap-3">
            <Button
              variant={theme === "dark" ? "primary" : "outline"}
              onClick={() => setTheme("dark")}
              size="sm"
            >
              <Moon className="h-4 w-4" /> Obsidian Dark
            </Button>
            <Button
              variant={theme === "light" ? "primary" : "outline"}
              onClick={() => setTheme("light")}
              size="sm"
            >
              <Sun className="h-4 w-4" /> Slate Light
            </Button>
          </div>
        </Card>
      </div>

      {/* Simulated Subscription */}
      <Card className="p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold">Subscription Plan &amp; Actual Usage Metering</h2>
            <p className="text-xs text-[var(--text-secondary)]">
              SQLite-backed monthly quota enforcement across predictions, replay runs, and report exports.
            </p>
          </div>
          <Badge variant="warning">
            <Info className="h-3.5 w-3.5" />
            Simulated SaaS Billing — Demonstration Mode
          </Badge>
        </div>

        {isLoading ? (
          <Skeleton className="h-32 w-full" />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {(plansData?.plans || []).map((p: any) => {
              const active = billing?.plan_tier === p.id;
              return (
                <Card
                  key={p.id}
                  className={`p-4 flex flex-col justify-between gap-4 ${
                    active ? "border-[var(--accent-primary)] ring-1 ring-[var(--accent-primary)]/40" : ""
                  }`}
                >
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-sm">{p.name}</span>
                      {active && (
                        <Badge variant="success">
                          <CheckCircle2 className="h-3 w-3" /> Active
                        </Badge>
                      )}
                    </div>
                    <div className="font-mono-tech text-base font-semibold">{p.price_label}</div>
                    <div className="text-xs text-[var(--text-muted)]">
                      Flows: {p.monthly_flow_limit < 0 ? "Unlimited" : formatNumber(p.monthly_flow_limit)} / mo
                    </div>
                  </div>
                  {canManage ? (
                    <Button
                      size="sm"
                      variant={active ? "outline" : "primary"}
                      disabled={active || busy}
                      onClick={() => switchPlan(p.id)}
                    >
                      {active ? "Current Plan" : `Switch to ${p.name}`}
                    </Button>
                  ) : (
                    <span className="text-[11px] text-[var(--text-muted)]">Admin required to switch plans</span>
                  )}
                </Card>
              );
            })}
          </div>
        )}
      </Card>
    </div>
  );
}
