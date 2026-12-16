import { create } from "zustand";
import { api } from "@/lib/api";

export interface AuthUser {
  id: number;
  username: string;
  full_name: string;
  role: "admin" | "analyst";
  is_active: boolean;
  expires_at?: string;
  permissions: string[];
}

interface AuthState {
  user: AuthUser | null;
  needsInitialAdmin: boolean;
  initialized: boolean;
  loading: boolean;
  fetchAuthStatus: () => Promise<void>;
  setUser: (user: AuthUser | null) => void;
  logout: () => Promise<void>;
  hasPermission: (perm: string) => boolean;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  needsInitialAdmin: false,
  initialized: false,
  loading: false,
  fetchAuthStatus: async () => {
    set({ loading: true });
    try {
      const { data } = await api.get("/auth/status");
      set({
        user: data.authenticated ? data.user : null,
        needsInitialAdmin: Boolean(data.needs_initial_admin),
        initialized: true,
        loading: false,
      });
    } catch {
      set({ user: null, initialized: true, loading: false });
    }
  },
  setUser: (user) => set({ user, needsInitialAdmin: false, initialized: true }),
  logout: async () => {
    try {
      await api.post("/auth/logout");
    } catch {
      // ignore if already expired
    }
    set({ user: null });
  },
  hasPermission: (perm) => {
    const u = get().user;
    if (!u) return false;
    return u.permissions.includes(perm);
  },
}));
