import { useCallback, useEffect, useState } from "react";
import { Activity, ShoppingBag, TrendingDown, ShieldAlert, GitBranch, Timer } from "lucide-react";
import { api } from "./api";
import type { LineageResponse, Offer, OverviewResponse, Product, StackArtifact, TimingResponse, WatchdogResponse } from "./types";
import { ElasticityCommand } from "./components/ElasticityCommand";
import { StorefrontLab } from "./components/StorefrontLab";
import { MarginRtoWaterfall } from "./components/MarginRtoWaterfall";
import { DecisionTiming } from "./components/DecisionTiming";
import { PipelineDlqWatchdog } from "./components/PipelineDlqWatchdog";
import { DbtLineageHub } from "./components/DbtLineageHub";

type Tab = "elasticity" | "storefront" | "timing" | "waterfall" | "watchdog" | "lineage";

const TABS: { id: Tab; label: string; icon: typeof Activity }[] = [
  { id: "elasticity", label: "Elasticity OS", icon: Activity },
  { id: "storefront", label: "Storefront Lab", icon: ShoppingBag },
  { id: "timing", label: "Timing Lab", icon: Timer },
  { id: "waterfall", label: "Margin & RTO", icon: TrendingDown },
  { id: "watchdog", label: "DLQ & SCD2", icon: ShieldAlert },
  { id: "lineage", label: "dbt & Stack", icon: GitBranch },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("elasticity");
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [watchdog, setWatchdog] = useState<WatchdogResponse | null>(null);
  const [timing, setTiming] = useState<TimingResponse | null>(null);
  const [lineage, setLineage] = useState<LineageResponse | null>(null);
  const [artifacts, setArtifacts] = useState<StackArtifact[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  const refreshAll = useCallback(async () => {
    const [ov, cat, wd, tm, ln, art] = await Promise.all([
      api.overview(),
      api.catalog(),
      api.watchdog(),
      api.timing(),
      api.lineage(),
      api.stackArtifacts(),
    ]);
    setOverview(ov);
    setProducts(cat.products);
    setOffers(cat.offers);
    setWatchdog(wd);
    setTiming(tm);
    setLineage(ln);
    setArtifacts(art.artifacts);
  }, []);

  useEffect(() => {
    refreshAll()
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [refreshAll]);

  const handleSimulate = async (n: number) => {
    setBusy(true);
    try {
      const res = await api.simulate(n, true);
      await refreshAll();
      showToast(`+${res.batch.promoted_to_silver} events promoted • ${res.batch.quarantined_to_dlq} DLQ • dbt ${res.dbt?.ok ? "PASS" : "FAIL"}`);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    setBusy(true);
    try {
      await api.reset();
      await refreshAll();
      showToast("Lakehouse reset to clean deterministic seed (1,800 sessions).");
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleCheckout = async (payload: any) => {
    setBusy(true);
    try {
      const res = await api.checkout(payload);
      await refreshAll();
      showToast(
        res.blocked_by_dlq
          ? `Exploit blocked by bronze.dlq (${res.order_id})`
          : `Live order ${res.order_id} reconciled through Delta + dbt`
      );
      return res;
    } finally {
      setBusy(false);
    }
  };

  const handleChaos = async (kind: any) => {
    setBusy(true);
    try {
      const res = await api.chaos(kind);
      await refreshAll();
      return res;
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateOffer = async (offer_id: string, payload: any) => {
    setBusy(true);
    try {
      const res = await api.updateOffer(offer_id, payload);
      await refreshAll();
      showToast(`SCD2 updated ${offer_id} → v${res.offer.version}`);
      return res;
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-cream">
        <div className="card-editorial p-8 text-center space-y-2 bg-limepop">
          <div className="font-display text-2xl font-bold">Booting OfferPulse…</div>
          <div className="text-xs font-mono">Loading Delta Lake + DuckDB + dbt lineage</div>
        </div>
      </div>
    );
  }

  if (error && !overview) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="card-editorial p-6 max-w-md bg-blush/50 space-y-2">
          <h1 className="font-display font-bold text-lg text-coral">Could not connect to OfferPulse API</h1>
          <p className="text-xs font-mono">{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-cream flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 bg-cream/95 backdrop-blur border-b-[1.5px] border-charcoal">
        <div className="max-w-7xl mx-auto px-4 md:px-6 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 shrink-0">
            <div className="w-9 h-9 rounded-xl bg-limepop border-[1.5px] border-charcoal shadow-pop-sm flex items-center justify-center font-display font-bold text-lg">
              O
            </div>
            <div>
              <div className="font-display font-bold text-lg leading-none tracking-tight">OfferPulse</div>
              <div className="text-[10px] font-mono text-charcoal/60 leading-none mt-1">
                Discount &amp; Margin OS
              </div>
            </div>
          </div>

          <nav className="flex items-center gap-1.5 overflow-x-auto py-1">
            {TABS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setTab(id)}
                className={`inline-flex items-center gap-1.5 px-2.5 lg:px-3.5 py-1.5 rounded-full text-xs font-display font-semibold border-[1.5px] whitespace-nowrap transition-all ${
                  tab === id
                    ? "bg-charcoal text-limepop border-charcoal shadow-pop-sm"
                    : "bg-white text-charcoal border-charcoal/25 hover:border-charcoal"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {label}
                {id === "watchdog" && overview && overview.kpis.dlq_count > 0 && (
                  <span className="ml-0.5 px-1.5 py-0 rounded-full text-[10px] bg-coral text-white font-mono">
                    {overview.kpis.dlq_count}
                  </span>
                )}
              </button>
            ))}
          </nav>

          <div className="hidden lg:flex items-center gap-2 text-[11px] font-mono">
            <button
              onClick={() => setTab("lineage")}
              title="View verified Databricks Free Edition, ADF & Airflow evidence"
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-charcoal border border-charcoal text-limepop hover:opacity-90 transition whitespace-nowrap"
            >
              <span className="w-2 h-2 rounded-full bg-limepop animate-pulse" />
              DATABRICKS 55/55 ✓
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl w-full mx-auto px-4 md:px-6 py-6 flex-1">
        {toast && (
          <div className="fixed bottom-5 right-5 z-50 bg-charcoal text-limepop border-[1.5px] border-limepop rounded-2xl px-4 py-3 text-xs font-mono shadow-pop max-w-sm">
            {toast}
          </div>
        )}

        {tab === "elasticity" && overview && (
          <ElasticityCommand
            data={overview}
            busy={busy}
            onSimulate={handleSimulate}
            onReset={handleReset}
          />
        )}
        {tab === "storefront" && (
          <StorefrontLab
            products={products}
            offers={offers}
            busy={busy}
            onCheckout={handleCheckout}
          />
        )}
        {tab === "timing" && timing && <DecisionTiming data={timing} />}
        {tab === "waterfall" && overview && (
          <MarginRtoWaterfall overview={overview} watchdog={watchdog} />
        )}
        {tab === "watchdog" && watchdog && (
          <PipelineDlqWatchdog
            data={watchdog}
            busy={busy}
            onChaos={handleChaos}
            onUpdateOffer={handleUpdateOffer}
          />
        )}
        {tab === "lineage" && lineage && (
          <DbtLineageHub lineage={lineage} artifacts={artifacts} />
        )}
      </main>

      <footer className="border-t border-charcoal/15 bg-white/70">
        <div className="max-w-7xl mx-auto px-4 md:px-6 py-3 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-charcoal/60">
          <span>OfferPulse • ADF · Databricks · dbt · Airflow · DuckDB + delta-rs</span>
          <span>Synthetic dataset · Independent portfolio project</span>
        </div>
      </footer>
    </div>
  );
}
