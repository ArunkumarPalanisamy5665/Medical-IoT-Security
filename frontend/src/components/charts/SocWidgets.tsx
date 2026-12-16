import type { EChartsOption } from "echarts";
import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { EChartBox, useChartThemeTokens } from "@/components/charts/EChartBox";
import { Card } from "@/components/ui/Primitives";

export function SparklineMetricCard({
  label,
  value,
  deltaText,
  deltaPositive,
  icon: Icon,
  bars,
  accentColor = "var(--accent-primary)",
}: {
  label: string;
  value: string | number;
  deltaText: string;
  deltaPositive?: boolean;
  icon: React.ComponentType<{ className?: string }>;
  bars: number[];
  accentColor?: string;
}) {
  const maxBar = Math.max(1, ...bars);
  return (
    <Card className="p-4 flex flex-col justify-between gap-3">
      <div className="flex items-center gap-2 text-xs font-medium text-[var(--text-secondary)]">
        <Icon className="h-3.5 w-3.5 text-[var(--accent-primary)]" />
        <span>{label}</span>
      </div>
      <div className="flex items-end justify-between gap-3">
        <div>
          <div className="font-mono-tech text-2xl font-bold tracking-tight" style={{ color: accentColor }}>
            {value}
          </div>
          <div
            className={`mt-1 inline-flex items-center gap-0.5 text-[11px] font-medium ${
              deltaPositive ? "text-emerald-400" : "text-amber-400"
            }`}
          >
            {deltaPositive ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
            <span>{deltaText}</span>
          </div>
        </div>
        <div className="flex items-end gap-1 h-10">
          {bars.map((b, i) => (
            <div
              key={i}
              className="w-1.5 rounded-t-sm transition-all"
              style={{
                height: `${Math.max(15, Math.round((b / maxBar) * 100))}%`,
                backgroundColor: i === bars.length - 1 ? accentColor : "var(--border-subtle)",
              }}
            />
          ))}
        </div>
      </div>
    </Card>
  );
}

export function SemiCircleAlertGauge({
  percent,
  subtitle,
  criticalPct,
  warningPct,
}: {
  percent: number;
  subtitle: string;
  criticalPct: number;
  warningPct: number;
}) {
  const ct = useChartThemeTokens();
  const cStop = Math.min(1, Math.max(0.05, criticalPct / 100));
  const wStop = Math.min(1, Math.max(cStop + 0.05, (criticalPct + warningPct) / 100));

  const option: EChartsOption = {
    series: [
      {
        type: "gauge",
        startAngle: 180,
        endAngle: 0,
        min: 0,
        max: 100,
        radius: "105%",
        center: ["50%", "74%"],
        axisLine: {
          lineStyle: {
            width: 12,
            color: [
              [cStop, "#EF4444"],
              [wStop, "#F59E0B"],
              [1, ct.gridColor],
            ],
          },
        },
        pointer: { show: false },
        axisTick: { show: false },
        splitLine: { show: false },
        axisLabel: { show: false },
        detail: {
          offsetCenter: [0, "-18%"],
          formatter: () => `{val|${percent.toFixed(1)}%}\n{sub|${subtitle}}`,
          rich: {
            val: {
              fontSize: 22,
              fontWeight: 700,
              fontFamily: "JetBrains Mono, monospace",
              color: ct.titleColor,
              lineHeight: 28,
            },
            sub: {
              fontSize: 11,
              color: ct.textColor,
              lineHeight: 16,
            },
          },
        },
        data: [{ value: percent }],
      },
    ],
  };

  return <EChartBox option={option} height={165} />;
}

export function MiniProgressRings({
  items,
}: {
  items: { label: string; pct: number; count: number; color: string }[];
}) {
  return (
    <div className="grid grid-cols-3 gap-2 pt-1">
      {items.map((item) => {
        const deg = Math.min(360, Math.max(0, Math.round((item.pct / 100) * 360)));
        return (
          <div key={item.label} className="flex flex-col items-center text-center gap-1.5">
            <span className="text-[11px] text-[var(--text-secondary)] truncate w-full">{item.label}</span>
            <div
              className="relative flex h-14 w-14 items-center justify-center rounded-full"
              style={{
                background: `conic-gradient(${item.color} ${deg}deg, var(--border-subtle) ${deg}deg)`,
              }}
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-full bg-[var(--bg-surface)] font-mono-tech text-xs font-bold">
                {item.pct}%
              </div>
            </div>
            <span className="font-mono-tech text-[11px] text-[var(--text-muted)]">
              {item.count.toLocaleString()}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export function ThreatRadarChart({
  confidence,
  riskScore,
  severityWeight,
  anomalyPct,
}: {
  confidence: number;
  riskScore: number;
  severityWeight: number;
  anomalyPct: number;
}) {
  const ct = useChartThemeTokens();
  const option: EChartsOption = {
    tooltip: {
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.titleColor, fontSize: 11 },
    },
    radar: {
      radius: "52%",
      indicator: [
        { name: "Confidence", max: 100 },
        { name: "Risk", max: 100 },
        { name: "Severity", max: 100 },
        { name: "Anomaly", max: 100 },
        { name: "Impact", max: 100 },
      ],
      axisName: { color: ct.textColor, fontSize: 10 },
      splitLine: { lineStyle: { color: ct.gridColor } },
      splitArea: { areaStyle: { color: ["transparent"] } },
      axisLine: { lineStyle: { color: ct.gridColor } },
    },
    series: [
      {
        type: "radar",
        data: [
          {
            value: [
              Math.round(confidence),
              Math.round(riskScore),
              Math.round(severityWeight * 100),
              Math.round(anomalyPct),
              Math.round((riskScore + severityWeight * 100) / 2),
            ],
            name: "Incident Profile",
            areaStyle: { color: "rgba(239, 68, 68, 0.25)" },
            lineStyle: { color: "#EF4444", width: 2 },
            itemStyle: { color: "#EF4444" },
          },
        ],
      },
    ],
  };

  return <EChartBox option={option} height={210} />;
}

export function IoMTTopologyGraph({
  mode,
  categoryCounts,
  latestCategory,
}: {
  mode: "network" | "heatmap";
  categoryCounts: Record<string, number>;
  latestCategory?: string;
}) {
  const ct = useChartThemeTokens();

  const total = Math.max(
    1,
    Object.values(categoryCounts).reduce((a, b) => a + b, 0)
  );
  const pctFor = (cat: string) =>
    Math.round(((categoryCounts[cat] || 0) / total) * 100);

  const nodeColor = (cat: string, defaultColor: string) => {
    if (latestCategory && latestCategory.toLowerCase() === cat.toLowerCase()) {
      return cat.toLowerCase() === "normal" ? "#10B981" : "#EF4444";
    }
    if ((categoryCounts[cat] || 0) > 0 && cat !== "Normal") return "#F59E0B";
    return defaultColor;
  };

  if (mode === "heatmap") {
    const cats = ["Normal", "Recon", "DoS", "DDoS", "MQTT", "Spoofing"];
    const heatOption: EChartsOption = {
      tooltip: {
        position: "top",
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.titleColor },
      },
      grid: { left: 85, right: 20, top: 20, bottom: 35 },
      xAxis: {
        type: "category",
        data: ["Gateway", "ECG", "Pump", "MQTT Broker", "Thermometer"],
        axisLabel: { color: ct.textColor, fontSize: 11 },
      },
      yAxis: {
        type: "category",
        data: cats,
        axisLabel: { color: ct.textColor, fontSize: 11 },
      },
      visualMap: {
        min: 0,
        max: Math.max(1, ...Object.values(categoryCounts)),
        show: false,
        inRange: { color: [ct.gridColor, "#F59E0B", "#EF4444"] },
      },
      series: [
        {
          type: "heatmap",
          data: cats.flatMap((c, yi) =>
            [0, 1, 2, 3, 4].map((xi) => [
              xi,
              yi,
              xi === 0 ? categoryCounts[c] || 0 : Math.round((categoryCounts[c] || 0) * ((xi % 2) + 0.5)),
            ])
          ),
          label: { show: true, color: "#FFFFFF", fontSize: 10 },
        },
      ],
    };
    return <EChartBox option={heatOption} height={410} />;
  }

  const nodes = [
    {
      name: "IoMT Gateway\n(HP09-AD)",
      x: 320,
      y: 210,
      symbolSize: 52,
      itemStyle: { color: "#F97316", borderColor: "#FDBA74", borderWidth: 2 },
    },
    {
      name: `Heart Monitor\nCPAP #401 (${pctFor("Normal")}% Normal)`,
      x: 530,
      y: 95,
      symbolSize: 38,
      itemStyle: { color: nodeColor("Normal", "#10B981") },
    },
    {
      name: `Tensiometer\nOMRON M2 (${categoryCounts["DDoS"] || 0} DDoS)`,
      x: 120,
      y: 120,
      symbolSize: 38,
      itemStyle: { color: nodeColor("DDoS", "#EF4444") },
    },
    {
      name: `Laser Thermometer\nCP65234 (${categoryCounts["Recon"] || 0} Recon)`,
      x: 145,
      y: 300,
      symbolSize: 36,
      itemStyle: { color: nodeColor("Recon", "#F59E0B") },
    },
    {
      name: `MQTT Broker\n(${categoryCounts["MQTT"] || 0} MQTT)`,
      x: 470,
      y: 320,
      symbolSize: 40,
      itemStyle: { color: nodeColor("MQTT", "#8B5CF6") },
    },
    {
      name: `Infusion Pump\n(${categoryCounts["DoS"] || 0} DoS / ${categoryCounts["Spoofing"] || 0} Spoof)`,
      x: 540,
      y: 215,
      symbolSize: 36,
      itemStyle: { color: nodeColor("DoS", "#38BDF8") },
    },
  ];

  const links = [
    { source: 0, target: 1, lineStyle: { color: "#10B981", width: 2.5 } },
    { source: 0, target: 2, lineStyle: { color: "#EF4444", width: 2.5 } },
    { source: 0, target: 3, lineStyle: { color: "#F59E0B", width: 2 } },
    { source: 0, target: 4, lineStyle: { color: "#8B5CF6", width: 2 } },
    { source: 0, target: 5, lineStyle: { color: "#38BDF8", width: 2 } },
  ];

  const graphOption: EChartsOption = {
    tooltip: {
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.titleColor, fontSize: 12 },
    },
    series: [
      {
        type: "graph",
        layout: "none",
        roam: true,
        label: {
          show: true,
          position: "bottom",
          color: ct.titleColor,
          fontSize: 11,
          fontFamily: "Inter, sans-serif",
        },
        edgeSymbol: ["circle", "arrow"],
        edgeSymbolSize: [4, 8],
        data: nodes,
        links,
        lineStyle: { curveness: 0.15, opacity: 0.85 },
      },
    ],
  };

  return <EChartBox option={graphOption} height={410} />;
}
