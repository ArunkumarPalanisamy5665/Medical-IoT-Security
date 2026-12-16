import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import type { EChartsOption } from "echarts";
import { useThemeStore } from "@/stores/themeStore";

export function useChartThemeTokens() {
  const theme = useThemeStore((s) => s.theme);
  const isDark = theme === "dark";
  return {
    isDark,
    textColor: isDark ? "#94A3B8" : "#475569",
    titleColor: isDark ? "#F8FAFC" : "#0F172A",
    gridColor: isDark ? "#1E293B" : "#E2E8F0",
    tooltipBg: isDark ? "#0D1322" : "#FFFFFF",
    tooltipBorder: isDark ? "#334155" : "#CBD5E1",
    accent: isDark ? "#38BDF8" : "#0284C7",
    secondary: isDark ? "#6366F1" : "#4F46E5",
  };
}

export function EChartBox({
  option,
  height = 300,
  className = "",
}: {
  option: EChartsOption;
  height?: number;
  className?: string;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const theme = useThemeStore((s) => s.theme);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const instance = echarts.init(el);
    chartRef.current = instance;

    const ro = new ResizeObserver(() => {
      instance.resize();
    });
    ro.observe(el);

    return () => {
      ro.disconnect();
      instance.dispose();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!chartRef.current) return;
    chartRef.current.setOption(option, { notMerge: true });
  }, [option, theme]);

  return (
    <div
      ref={containerRef}
      style={{ height: `${height}px`, width: "100%" }}
      className={className}
    />
  );
}
