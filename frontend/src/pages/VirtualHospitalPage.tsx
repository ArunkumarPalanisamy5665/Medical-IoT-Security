import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Activity, Cpu, Info, Network, ShieldAlert } from "lucide-react";
import type { EChartsOption } from "echarts";
import { api } from "@/lib/api";
import { EChartBox, useChartThemeTokens } from "@/components/charts/EChartBox";
import { Badge, Button, Card, RiskBadge } from "@/components/ui/Primitives";

interface VirtualDevice {
  id: string;
  name: string;
  role: string;
  ward: string;
  protocol: string;
  mappedCategory: string;
  x: number;
  y: number;
  controls: string[];
}

const VIRTUAL_DEVICES: VirtualDevice[] = [
  {
    id: "gateway",
    name: "Network Gateway",
    role: "Core IoMT Edge Router (HP09-AD)",
    ward: "Hospital Core VLAN",
    protocol: "TCP / UDP / TLS",
    mappedCategory: "DDoS",
    x: 340,
    y: 210,
    controls: [
      "Enable SYN/UDP flood rate-limiting at the IoMT gateway.",
      "Isolate clinical VLAN segments and verify CPU headroom.",
    ],
  },
  {
    id: "ecg",
    name: "ECG Monitor",
    role: "Illustrative Cardiac Telemetry",
    ward: "Ward A — Cardiology",
    protocol: "TCP / TLS",
    mappedCategory: "Normal",
    x: 560,
    y: 85,
    controls: ["Maintain passive flow telemetry baseline and mTLS certificate rotation."],
  },
  {
    id: "ventilator",
    name: "Ventilator",
    role: "Illustrative ICU Respiratory Unit",
    ward: "ICU — Bay 02",
    protocol: "TCP / MQTT",
    mappedCategory: "DoS",
    x: 580,
    y: 210,
    controls: ["Configure connection timeouts and QoS prioritization for critical telemetry."],
  },
  {
    id: "pump",
    name: "Infusion Pump",
    role: "Illustrative Medication Delivery",
    ward: "ICU — Bay 04",
    protocol: "TCP / ARP",
    mappedCategory: "Spoofing",
    x: 540,
    y: 335,
    controls: ["Enable Dynamic ARP Inspection (DAI) and 802.1X port authentication."],
  },
  {
    id: "oximeter",
    name: "Pulse Oximeter",
    role: "Illustrative SpO2 Sensor",
    ward: "Ward B — Recovery",
    protocol: "UDP / ICMP",
    mappedCategory: "Recon",
    x: 120,
    y: 100,
    controls: ["Block unauthorized ICMP/port-scanning probes at the internal firewall."],
  },
  {
    id: "bed",
    name: "Smart Hospital Bed",
    role: "Illustrative Patient Care Telemetry",
    ward: "Room 204",
    protocol: "MQTT",
    mappedCategory: "MQTT",
    x: 110,
    y: 225,
    controls: ["Enforce MQTT broker mTLS authentication and topic ACLs."],
  },
  {
    id: "sensor",
    name: "Medical Sensor",
    role: "Illustrative Environmental / Vital Node",
    ward: "Telemetry Hub",
    protocol: "MQTT / TCP",
    mappedCategory: "MQTT",
    x: 150,
    y: 340,
    controls: ["Validate MQTT payload schemas and limit connect rate."],
  },
];

export function VirtualHospitalPage() {
  const ct = useChartThemeTokens();
  const [selectedId, setSelectedId] = useState<string>("gateway");

  const { data: alertsData } = useQuery({
    queryKey: ["hospital-alerts"],
    queryFn: async () => (await api.get("/alerts?limit=50")).data,
    refetchInterval: 5000,
  });

  const alerts: any[] = alertsData?.alerts || [];
  const selectedDevice = VIRTUAL_DEVICES.find((d) => d.id === selectedId) || VIRTUAL_DEVICES[0];

  const countForCategory = (cat: string) =>
    alerts.filter((a) => a.predicted_category.toLowerCase() === cat.toLowerCase()).length;

  const deviceAlerts = alerts.filter(
    (a) => a.predicted_category.toLowerCase() === selectedDevice.mappedCategory.toLowerCase()
  );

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
        },
        edgeSymbol: ["circle", "arrow"],
        edgeSymbolSize: [4, 8],
        data: VIRTUAL_DEVICES.map((d) => {
          const hits = countForCategory(d.mappedCategory);
          const color =
            d.id === "gateway"
              ? "#F97316"
              : d.mappedCategory === "Normal"
              ? "#10B981"
              : hits > 0
              ? "#EF4444"
              : "#38BDF8";
          return {
            name: `${d.name}\n(${hits > 0 ? `${hits} ${d.mappedCategory}` : "Virtual"})`,
            value: d.id,
            x: d.x,
            y: d.y,
            symbolSize: d.id === "gateway" ? 50 : 36,
            itemStyle: {
              color,
              borderColor: d.id === selectedId ? "#FFFFFF" : "transparent",
              borderWidth: d.id === selectedId ? 3 : 0,
            },
          };
        }),
        links: VIRTUAL_DEVICES.filter((d) => d.id !== "gateway").map((d, idx) => ({
          source: 0,
          target: idx + 1,
          lineStyle: {
            color: countForCategory(d.mappedCategory) > 0 && d.mappedCategory !== "Normal" ? "#EF4444" : "#10B981",
            width: 2.2,
            curveness: 0.14,
          },
        })),
      },
    ],
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Virtual Hospital Network</h1>
          <p className="text-xs text-[var(--text-secondary)]">
            Illustrative 7-node IoMT topology mapped to recorded CICIoMT2024 replay categories.
          </p>
        </div>
        <Link to="/app/replay">
          <Button size="sm">Open Live SSE Replay</Button>
        </Link>
      </div>

      <Card className="p-3 border-amber-500/30 bg-amber-500/10 flex items-center gap-2.5 text-xs font-medium text-amber-400">
        <Info className="h-4 w-4 shrink-0" />
        <span>
          Virtual / Illustrative Devices Only — No physical medical devices are connected. Dataset records are mapped illustratively by attack category, not hardware MAC/IP identity.
        </span>
      </Card>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-8 p-4 space-y-3">
          <div className="flex flex-wrap gap-1.5">
            {VIRTUAL_DEVICES.map((d) => (
              <Button
                key={d.id}
                size="sm"
                variant={selectedId === d.id ? "primary" : "outline"}
                onClick={() => setSelectedId(d.id)}
              >
                {d.name}
              </Button>
            ))}
          </div>
          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-2">
            <EChartBox option={graphOption} height={420} />
          </div>
        </Card>

        <Card className="lg:col-span-4 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Network className="h-4 w-4 text-[var(--accent-primary)]" />
              <h2 className="text-base font-bold">{selectedDevice.name}</h2>
            </div>
            <Badge variant="default">Virtual Node</Badge>
          </div>

          <div className="space-y-2 text-xs">
            <div className="flex justify-between border-b border-[var(--border-subtle)] pb-1.5">
              <span className="text-[var(--text-muted)]">Role</span>
              <span className="font-medium text-right">{selectedDevice.role}</span>
            </div>
            <div className="flex justify-between border-b border-[var(--border-subtle)] pb-1.5">
              <span className="text-[var(--text-muted)]">Ward / Segment</span>
              <span className="font-medium">{selectedDevice.ward}</span>
            </div>
            <div className="flex justify-between border-b border-[var(--border-subtle)] pb-1.5">
              <span className="text-[var(--text-muted)]">Protocol Profile</span>
              <span className="font-mono-tech">{selectedDevice.protocol}</span>
            </div>
            <div className="flex justify-between border-b border-[var(--border-subtle)] pb-1.5">
              <span className="text-[var(--text-muted)]">Illustrative Mapping</span>
              <Badge variant={selectedDevice.mappedCategory === "Normal" ? "success" : "warning"}>
                {selectedDevice.mappedCategory}
              </Badge>
            </div>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
              Associated Replay Alerts ({deviceAlerts.length})
            </h3>
            {deviceAlerts.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)] flex items-center gap-1.5">
                <Activity className="h-3.5 w-3.5" /> No malicious {selectedDevice.mappedCategory} alerts recorded yet.
              </p>
            ) : (
              <div className="space-y-2 max-h-40 overflow-y-auto">
                {deviceAlerts.slice(0, 5).map((a) => (
                  <div key={a.id} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-alt)] p-2.5 text-xs flex justify-between items-center">
                    <div>
                      <div className="font-semibold">{a.predicted_category}</div>
                      <div className="font-mono-tech text-[10px] text-[var(--text-muted)]">Score {a.risk_score}</div>
                    </div>
                    <RiskBadge level={a.severity} />
                  </div>
                ))}
              </div>
            )}
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1.5 flex items-center gap-1">
              <ShieldAlert className="h-3.5 w-3.5 text-[var(--accent-primary)]" /> Recommended Controls
            </h3>
            <ul className="list-disc pl-4 space-y-1 text-xs text-[var(--text-secondary)]">
              {selectedDevice.controls.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </div>
          <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
            <Cpu className="h-3 w-3" /> Security status updates automatically from SQLite alerts.
          </div>
        </Card>
      </div>
    </div>
  );
}
