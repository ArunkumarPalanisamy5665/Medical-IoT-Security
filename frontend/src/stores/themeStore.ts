import { create } from "zustand";

export type AppTheme = "dark" | "light";

interface ThemeState {
  theme: AppTheme;
  setTheme: (theme: AppTheme) => void;
  toggleTheme: () => void;
}

function applyThemeClass(theme: AppTheme) {
  const root = document.documentElement;
  if (theme === "dark") {
    root.classList.add("dark");
    root.classList.remove("light");
  } else {
    root.classList.remove("dark");
    root.classList.add("light");
  }
  try {
    localStorage.setItem("iomt-theme", theme);
  } catch {
    // ignore storage errors
  }
}

const initialTheme: AppTheme = (() => {
  try {
    const saved = localStorage.getItem("iomt-theme");
    if (saved === "light" || saved === "dark") {
      applyThemeClass(saved);
      return saved;
    }
  } catch {
    // ignore
  }
  applyThemeClass("dark");
  return "dark";
})();

export const useThemeStore = create<ThemeState>((set, get) => ({
  theme: initialTheme,
  setTheme: (theme) => {
    applyThemeClass(theme);
    set({ theme });
  },
  toggleTheme: () => {
    const next: AppTheme = get().theme === "dark" ? "light" : "dark";
    applyThemeClass(next);
    set({ theme: next });
  },
}));
