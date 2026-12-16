import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Eye, EyeOff, Lock, ShieldCheck } from "lucide-react";
import { api, extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { PublicNavbar } from "@/components/layout/PublicNavbar";
import { Button, Card } from "@/components/ui/Primitives";

export function LoginPage() {
  const navigate = useNavigate();
  const { needsInitialAdmin, setUser } = useAuthStore();

  const [username, setUsername] = useState(needsInitialAdmin ? "admin" : "");
  const [fullName, setFullName] = useState("Security Administrator");

  useEffect(() => {
    if (needsInitialAdmin && !username) {
      setUsername("admin");
    }
  }, [needsInitialAdmin]);
  const [password, setPassword] = useState("");
  const [confirmPw, setConfirmPw] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (needsInitialAdmin) {
      if (password.length < 8) {
        setError("Password must be at least 8 characters long.");
        return;
      }
      if (password !== confirmPw) {
        setError("Passwords do not match.");
        return;
      }
    }

    setSubmitting(true);
    try {
      const endpoint = needsInitialAdmin ? "/auth/setup-admin" : "/auth/login";
      const payload = needsInitialAdmin
        ? { username, full_name: fullName, password }
        : { username, password };
      const { data } = await api.post(endpoint, payload);
      setUser(data.user);
      navigate("/app/overview", { replace: true });
    } catch (err) {
      setError(extractApiError(err, "Authentication failed."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <PublicNavbar />

      <div className="flex flex-1 items-center justify-center px-4 py-12">
        <Card className="w-full max-w-md p-6 sm:p-8 space-y-6">
          <div className="text-center space-y-2">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-[var(--accent-primary)]/15 text-[var(--accent-primary)] border border-[var(--accent-primary)]/30">
              {needsInitialAdmin ? <ShieldCheck className="h-6 w-6" /> : <Lock className="h-6 w-6" />}
            </div>
            <h1 className="text-xl font-bold">
              {needsInitialAdmin ? "Initial Administrator Setup" : "Sign In to IoMT SOC"}
            </h1>
            <p className="text-xs text-[var(--text-secondary)]">
              {needsInitialAdmin
                ? "No user accounts exist yet. Initialize the primary Administrator account."
                : "HttpOnly cookie session with Argon2id verification and server-side RBAC."}
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-lg border border-red-500/30 bg-red-500/10 px-3.5 py-2.5 text-xs font-medium text-red-400"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="auth-username" className="block text-xs font-medium text-[var(--text-secondary)]">
                Username
              </label>
              <input
                id="auth-username"
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Enter username"
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3.5 py-2 text-sm focus:border-[var(--accent-primary)] focus:outline-none"
              />
            </div>

            {needsInitialAdmin && (
              <div className="space-y-1.5">
                <label htmlFor="auth-fullname" className="block text-xs font-medium text-[var(--text-secondary)]">
                  Full Name
                </label>
                <input
                  id="auth-fullname"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3.5 py-2 text-sm focus:border-[var(--accent-primary)] focus:outline-none"
                />
              </div>
            )}

            <div className="space-y-1.5">
              <label htmlFor="auth-password" className="block text-xs font-medium text-[var(--text-secondary)]">
                Password
              </label>
              <div className="relative">
                <input
                  id="auth-password"
                  type={showPw ? "text" : "password"}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3.5 py-2 pr-10 text-sm focus:border-[var(--accent-primary)] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? "Hide password" : "Show password"}
                  className="absolute right-2.5 top-2.5 text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {needsInitialAdmin && (
              <div className="space-y-1.5">
                <label htmlFor="auth-confirm" className="block text-xs font-medium text-[var(--text-secondary)]">
                  Confirm Password
                </label>
                <input
                  id="auth-confirm"
                  type={showPw ? "text" : "password"}
                  required
                  value={confirmPw}
                  onChange={(e) => setConfirmPw(e.target.value)}
                  placeholder="Confirm password"
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] px-3.5 py-2 text-sm focus:border-[var(--accent-primary)] focus:outline-none"
                />
              </div>
            )}

            <Button type="submit" variant="primary" className="w-full" disabled={submitting}>
              {submitting
                ? "Authenticating..."
                : needsInitialAdmin
                ? "Create Administrator Account"
                : "Sign In"}
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
