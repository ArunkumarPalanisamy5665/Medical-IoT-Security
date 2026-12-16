import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Check, Info } from "lucide-react";
import { api } from "@/lib/api";
import { PublicNavbar } from "@/components/layout/PublicNavbar";
import { Badge, Button, Card, Skeleton } from "@/components/ui/Primitives";
import { formatNumber } from "@/lib/utils";

interface PlanItem {
  id: string;
  name: string;
  price_label: string;
  monthly_flow_limit: number;
  monthly_replay_limit: number;
  monthly_report_limit: number;
  description: string;
}

const FAQS = [
  {
    q: "Is billing real or connected to a payment gateway?",
    a: "No. Subscription plans and quotas are simulated locally in SQLite to demonstrate commercial B2B SaaS metering without external payment infrastructure.",
  },
  {
    q: "Are flow quotas actually enforced?",
    a: "Yes. Batch predictions, held-out dataset replay ticks, and report exports atomically increment monthly usage counters on the backend and enforce plan limits.",
  },
  {
    q: "Does this require physical medical IoT hardware?",
    a: "No. The framework operates strictly on real CICIoMT2024 network flow datasets and held-out test records.",
  },
];

export function PricingPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["public-plans"],
    queryFn: async () => (await api.get("/billing/plans")).data,
  });

  const plans: PlanItem[] = data?.plans || [];

  return (
    <div className="min-h-screen flex flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <PublicNavbar />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-12 sm:px-6">
        <div className="text-center max-w-2xl mx-auto space-y-3 mb-10">
          <Badge variant="warning">
            <Info className="h-3.5 w-3.5" />
            Simulated SaaS Billing — Demonstration Mode
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">
            Healthcare SOC Plans &amp; Flow Quotas
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Single-workspace enterprise cybersecurity tiers with SQLite-backed monthly usage metering. Administrators can switch plans in Settings.
          </p>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-80 w-full" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
            {plans.map((plan) => {
              const isPro = plan.id === "pro";
              return (
                <Card
                  key={plan.id}
                  className={`p-6 flex flex-col justify-between gap-6 ${
                    isPro ? "border-[var(--accent-primary)] ring-1 ring-[var(--accent-primary)]/40" : ""
                  }`}
                >
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <h2 className="text-lg font-bold">{plan.name}</h2>
                      {isPro && <Badge variant="accent">Recommended</Badge>}
                    </div>
                    <div className="font-mono-tech text-2xl font-bold">{plan.price_label}</div>
                    <p className="text-sm text-[var(--text-secondary)]">{plan.description}</p>
                    <ul className="space-y-2.5 pt-2 text-sm">
                      <li className="flex items-center gap-2">
                        <Check className="h-4 w-4 text-emerald-500 shrink-0" />
                        <span>
                          Flows / month:{" "}
                          <strong className="font-mono-tech">
                            {plan.monthly_flow_limit < 0 ? "Unlimited" : formatNumber(plan.monthly_flow_limit)}
                          </strong>
                        </span>
                      </li>
                      <li className="flex items-center gap-2">
                        <Check className="h-4 w-4 text-emerald-500 shrink-0" />
                        <span>
                          Replay runs / month:{" "}
                          <strong className="font-mono-tech">
                            {plan.monthly_replay_limit < 0 ? "Unlimited" : plan.monthly_replay_limit}
                          </strong>
                        </span>
                      </li>
                      <li className="flex items-center gap-2">
                        <Check className="h-4 w-4 text-emerald-500 shrink-0" />
                        <span>
                          Report exports / month:{" "}
                          <strong className="font-mono-tech">
                            {plan.monthly_report_limit < 0 ? "Unlimited" : plan.monthly_report_limit}
                          </strong>
                        </span>
                      </li>
                      <li className="flex items-center gap-2">
                        <Check className="h-4 w-4 text-emerald-500 shrink-0" />
                        <span>SHAP XAI, Risk Scoring &amp; RBAC</span>
                      </li>
                    </ul>
                  </div>

                  <Link to="/login">
                    <Button variant={isPro ? "primary" : "outline"} className="w-full">
                      Sign In to Activate
                    </Button>
                  </Link>
                </Card>
              );
            })}
          </div>
        )}

        <section className="mt-14 max-w-3xl mx-auto space-y-4">
          <h2 className="text-xl font-bold text-center">Frequently Asked Questions</h2>
          <div className="space-y-3">
            {FAQS.map((f) => (
              <Card key={f.q} className="p-5">
                <h3 className="text-sm font-semibold">{f.q}</h3>
                <p className="text-sm text-[var(--text-secondary)] mt-1">{f.a}</p>
              </Card>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
