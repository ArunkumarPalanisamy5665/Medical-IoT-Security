import { Link, useLocation } from "react-router-dom";
import { Moon, ShieldCheck, Sun } from "lucide-react";
import { Button } from "@/components/ui/Primitives";
import { useThemeStore } from "@/stores/themeStore";
import { useAuthStore } from "@/stores/authStore";

export function PublicNavbar() {
  const { theme, toggleTheme } = useThemeStore();
  const user = useAuthStore((s) => s.user);
  const { pathname } = useLocation();

  return (
    <header className="sticky top-0 z-40 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--accent-primary)]/15 text-[var(--accent-primary)] border border-[var(--accent-primary)]/30">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight">IoMT Shield SOC</div>
            <div className="text-[11px] text-[var(--text-muted)] hidden sm:block">
              Medical IoT Security Assessment
            </div>
          </div>
        </Link>

        <nav className="flex items-center gap-2 sm:gap-5">
          <Link
            to="/"
            className={`text-sm font-medium transition-colors ${
              pathname === "/"
                ? "text-[var(--accent-primary)]"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            Platform
          </Link>
          <Link
            to="/pricing"
            className={`text-sm font-medium transition-colors ${
              pathname === "/pricing"
                ? "text-[var(--accent-primary)]"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            Pricing
          </Link>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
            className="rounded-lg border border-[var(--border-subtle)] p-2 text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-surface-alt)] transition-colors cursor-pointer"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
          <Link to={user ? "/app/overview" : "/login"}>
            <Button size="sm" variant="primary">
              {user ? "Open SOC Console" : "Sign In"}
            </Button>
          </Link>
        </nav>
      </div>
    </header>
  );
}
