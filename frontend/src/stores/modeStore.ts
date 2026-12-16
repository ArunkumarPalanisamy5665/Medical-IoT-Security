import { create } from "zustand";

export type AppMode = "enterprise" | "academic";

interface ModeState {
  mode: AppMode;
  setMode: (mode: AppMode) => void;
}

const initialMode: AppMode = (() => {
  try {
    const saved = localStorage.getItem("iomt-app-mode");
    if (saved === "academic" || saved === "enterprise") return saved;
  } catch {
    // ignore
  }
  return "enterprise";
})();

export const useModeStore = create<ModeState>((set) => ({
  mode: initialMode,
  setMode: (mode) => {
    try {
      localStorage.setItem("iomt-app-mode", mode);
    } catch {
      // ignore
    }
    set({ mode });
  },
}));
