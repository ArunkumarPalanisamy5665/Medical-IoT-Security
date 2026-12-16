import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertOctagon,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileText,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Network,
  PlayCircle,
  Search,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Sun,
  Users,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { useModeStore } from "@/stores/modeStore";
import { useThemeStore } from "@/stores/themeStore";
import { Badge } from "@/components/ui/Primitives";
import { formatNumber } from "@/lib/utils";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  permission: string;
  modes: ("enterprise" | "academic")[];
}

const NAV_ITEMS: NavItem[] = [
  { to: "/app/academic", label: "Academic Demo", icon: GraduationCap, permission: "view_dashboard", modes: ["academic"] },
  { to: "/app/overview", label: "Dashboard", icon: LayoutDashboard, permission: "view_dashboard", modes: ["enterprise"] },
  { to: "/app/hospital", label: "Virtual Hospital", icon: Network, permission: "view_dashboard", modes: ["enterprise", "academic"] },
  { to: "/app/replay", label: "Map & Replay", icon: PlayCircle, permission: "run_replay", modes: ["enterprise", "academic"] },
  { to: "/app/incidents", label: "Alerts & Incidents", icon: AlertOctagon, permission: "view_dashboard", modes: ["enterprise"] },
  { to: "/app/predict", label: "Threat Hunt", icon: ShieldAlert, permission: "run_prediction", modes: ["enterprise"] },
  { to: "/app/models", label: "Detections & ML", icon: Cpu, permission: "view_model_eval", modes: ["enterprise", "academic"] },
  { to: "/app/xai", label: "Explainable AI", icon: Activity, permission: "view_xai", modes: ["enterprise", "academic"] },
  { to: "/app/reports", label: "Reports", icon: FileText, permission: "export_reports", modes: ["enterprise", "academic"] },
  { to: "/app/datasets", label: "Datasets", icon: Database, permission: "manage_datasets", modes: ["enterprise"] },
  { to: "/app/preprocessing", label: "Preprocessing", icon: Sliders, permission: "run_preprocessing", modes: ["enterprise"] },
  { to: "/app/users", label: "Users & Audit", icon: Users, permission: "manage_users", modes: ["enterprise"] },
  { to: "/app/settings", label: "Settings & Plan", icon: Settings, permission: "view_dashboard", modes: ["enterprise", "academic"] },
];

export function AppShell() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [quickSearch, setQuickSearch] = useState("");
  const { theme, toggleTheme } = useThemeStore();
  const { mode, setMode } = useModeStore();
  const { user, hasPermission, logout } = useAuthStore();
  const navigate = useNavigate();

  const { data: billing } = useQuery({
    queryKey: ["billing-status"],
    queryFn: async () => (await api.get("/billing/status")).data,
    refetchInterval: 30000,
  });

  const visibleNav = NAV_ITEMS.filter(
    (item) => hasPermission(item.permission) && item.modes.includes(mode)
  );

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  function handleQuickSearch(e: React.FormEvent) {
    e.preventDefault();
    const q = quickSearch.trim().toLowerCase();
    if (!q) return;
    if (q.includes("replay") || q.includes("map") || q.includes("ddos") || q.includes("mqtt")) {
      navigate("/app/replay");
    } else if (q.includes("predict") || q.includes("hunt")) {
      navigate("/app/predict");
    } else if (q.includes("shap") || q.includes("xai")) {
      navigate("/app/xai");
    } else if (q.includes("report") || q.includes("pdf")) {
      navigate("/app/reports");
    } else if (q.includes("user") || q.includes("audit")) {
      navigate("/app/users");
    } else {
      navigate("/app/overview");
    }
  }

  const initials = (user?.full_name || "SA")
    .split(" ")
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-4">
          <Link to="/app/overview" className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-primary)]/15 text-[var(--accent-primary)] border border-[var(--accent-primary)]/30">
              <ShieldCheck className="h-5 w-5" />
            </div>
            {!collapsed && (
              <div className="truncate">
                <div className="text-sm font-bold leading-tight tracking-tight">IoMT Shield</div>
                <div className="text-[11px] text-[var(--text-muted)]">by Cyber SOC</div>
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label="Toggle sidebar"
            className="hidden lg:inline-flex rounded-md p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-alt)] cursor-pointer"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="space-y-1 p-3">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-all ${
                    isActive
                      ? "glow-nav-active text-[var(--accent-primary)]"
                      : "text-[var(--text-secondary)] border border-transparent hover:bg-[var(--bg-surface-alt)] hover:text-[var(--text-primary)]"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-[var(--border-subtle)] p-3 space-y-2">
        {!collapsed && (
          <div className="px-2 py-1 text-[10px] font-mono-tech text-[var(--text-muted)] space-y-0.5">
            <div>Engine: XGBoost + SHAP</div>
            <div>Mode: Dataset Evaluation</div>
          </div>
        )}
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-red-400 hover:bg-red-500/10 transition-colors cursor-pointer"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {!collapsed && <span>Sign Out</span>}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col shrink-0 border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] transition-all duration-200 ${
          collapsed ? "w-16" : "w-60"
        }`}
      >
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 w-64 bg-[var(--bg-surface)] border-r border-[var(--border-subtle)] flex flex-col">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation"
              className="absolute right-3 top-4 rounded-md p-1 text-[var(--text-muted)]"
            >
              <X className="h-4 w-4" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/90 px-4 py-2.5 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-3 flex-1 max-w-md">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              className="inline-flex lg:hidden rounded-lg border border-[var(--border-subtle)] p-2 text-[var(--text-secondary)]"
            >
              <Menu className="h-4 w-4" />
            </button>
            <form onSubmit={handleQuickSearch} className="relative w-full hidden sm:block">
              <Search className="h-3.5 w-3.5 absolute left-3 top-2.5 text-[var(--text-muted)]" />
              <input
                type="text"
                value={quickSearch}
                onChange={(e) => setQuickSearch(e.target.value)}
                placeholder="Search threats, replay, SHAP, reports..."
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] pl-8 pr-3 py-1.5 text-xs focus:border-[var(--accent-primary)] focus:outline-none"
              />
            </form>
          </div>

          <div className="flex items-center gap-2">
            {/* Academic / Enterprise Mode Switcher (never bypasses auth/RBAC/quotas) */}
            <div className="inline-flex rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] p-0.5 text-[11px] font-semibold">
              <button
                type="button"
                onClick={() => {
                  setMode("academic");
                  navigate("/app/academic");
                }}
                className={`rounded-md px-2.5 py-1 cursor-pointer transition-colors ${
                  mode === "academic"
                    ? "bg-[var(--accent-primary)] text-white"
                    : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                Academic
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("enterprise");
                  navigate("/app/overview");
                }}
                className={`rounded-md px-2.5 py-1 cursor-pointer transition-colors ${
                  mode === "enterprise"
                    ? "bg-[var(--accent-primary)] text-white"
                    : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                Enterprise
              </button>
            </div>
            {user && (
              <Badge variant={user.role === "admin" ? "warning" : "accent"} className="hidden md:inline-flex">
                {user.role === "admin" ? "ADMIN MODE" : "ANALYST MODE"}
              </Badge>
            )}
            {billing && (
              <Link to="/app/settings" className="hidden xl:inline-flex">
                <Badge variant="default" className="font-mono-tech">
                  {billing.plan_name} •{" "}
                  {billing.limits.monthly_flow_limit < 0
                    ? `${formatNumber(billing.usage.flows_analyzed)} flows`
                    : `${formatNumber(billing.usage.flows_analyzed)}/${formatNumber(
                        billing.limits.monthly_flow_limit
                      )}`}
                </Badge>
              </Link>
            )}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="rounded-lg border border-[var(--border-subtle)] p-2 text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-surface-alt)] transition-colors cursor-pointer"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            {user && (
              <Link
                to="/app/settings"
                className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-2.5 py-1 hover:border-[var(--accent-primary)]/40 transition-colors"
              >
                <div className="flex h-6 w-6 items-center justify-center rounded-full bg-[var(--accent-primary)]/20 text-[11px] font-bold text-[var(--accent-primary)]">
                  {initials}
                </div>
                <div className="hidden sm:block text-left leading-tight">
                  <div className="text-xs font-semibold">{user.full_name}</div>
                  <div className="text-[10px] font-mono-tech text-[var(--text-muted)]">@{user.username}</div>
                </div>
              </Link>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
