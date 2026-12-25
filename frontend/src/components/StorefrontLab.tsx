import { useRef, useState } from "react";
import { ShoppingBag, Plus, Minus, Sparkles, ShieldAlert, CheckCircle2, Trash2, Timer } from "lucide-react";
import type { Offer, Product, TimingEventInput } from "../types";
import { formatINR } from "../api";
import { ProductCardArt } from "./ProductCardArt";

interface Props {
  products: Product[];
  offers: Offer[];
  busy: boolean;
  onCheckout: (payload: {
    items: { sku: string; qty: number }[];
    offer_id: string;
    payment_mode: "prepaid" | "cod";
    stacked_extra_pct: number;
    simulate_late_rto: boolean;
    customer_segment: string;
    timing_events: TimingEventInput[];
    session_started_at: string;
  }) => Promise<any>;
}

export function StorefrontLab({ products, offers, busy, onCheckout }: Props) {
  const [cart, setCart] = useState<Record<string, number>>({ "MX-FLY-STICK": 1, "MX-CURL-120": 1 });
  const [offerId, setOfferId] = useState<string>("FREE_MINI");
  const [paymentMode, setPaymentMode] = useState<"prepaid" | "cod">("prepaid");
  const [segment, setSegment] = useState<string>("persuadable");
  const [simulateRto, setSimulateRto] = useState(false);
  const [stackExploit, setStackExploit] = useState(false);
  const [result, setResult] = useState<any | null>(null);

  // Real browser micro-interaction telemetry stopwatch
  const sessionStartRef = useRef<string>(new Date().toISOString());
  const hoverStartRef = useRef<Record<string, number>>({});
  const [timingEvents, setTimingEvents] = useState<TimingEventInput[]>([]);

  const startHover = (key: string) => {
    if (document.visibilityState === "hidden") return;
    hoverStartRef.current[key] = performance.now();
  };

  const endHover = (
    key: string,
    targetOfferId: string,
    hover_element: "badge" | "pdp_price" | "coupon_drawer" | "min_cart_bar",
    sku?: string
  ) => {
    const started = hoverStartRef.current[key];
    if (started === undefined) return;
    delete hoverStartRef.current[key];
    if (document.visibilityState === "hidden") return;
    const dwellMs = Math.round(performance.now() - started);
    if (dwellMs < 50) return; // Ignore sub-50ms accidental pointer fly-bys
    setTimingEvents((prev) => [
      ...prev.slice(-39),
      {
        event_type: "offer_hover",
        event_ts: new Date().toISOString(),
        offer_id: targetOfferId,
        sku,
        dwell_ms: Math.min(dwellMs, 600_000),
        hover_element,
      },
    ]);
  };

  const selectOffer = (nextOfferId: string) => {
    if (nextOfferId !== offerId) {
      setTimingEvents((prev) => [
        ...prev.slice(-39),
        {
          event_type: "offer_toggle",
          event_ts: new Date().toISOString(),
          offer_id: nextOfferId,
          from_offer_id: offerId,
        },
      ]);
      setOfferId(nextOfferId);
    }
  };

  const add = (sku: string) => {
    setCart((c) => ({ ...c, [sku]: (c[sku] || 0) + 1 }));
    setTimingEvents((prev) => [
      ...prev.slice(-39),
      {
        event_type: "add_to_cart",
        event_ts: new Date().toISOString(),
        offer_id: offerId,
        sku,
      },
    ]);
  };

  const sub = (sku: string) =>
    setCart((c) => {
      const next = { ...c };
      if ((next[sku] || 0) <= 1) delete next[sku];
      else next[sku] -= 1;
      return next;
    });

  const hoverCount = timingEvents.filter((e) => e.event_type === "offer_hover").length;
  const toggleCount = timingEvents.filter((e) => e.event_type === "offer_toggle").length;
  const totalDwellSec =
    timingEvents
      .filter((e) => e.event_type === "offer_hover")
      .reduce((acc, e) => acc + (e.dwell_ms || 0), 0) / 1000;
  const firstHoverTs = timingEvents.find((e) => e.event_type === "offer_hover")?.event_ts;
  const firstAtcTs = timingEvents.find((e) => e.event_type === "add_to_cart")?.event_ts;
  const hoverToBagSec =
    firstHoverTs && firstAtcTs
      ? Math.max(0, (Date.parse(firstAtcTs) - Date.parse(firstHoverTs)) / 1000)
      : null;

  const cartLines = Object.entries(cart)
    .map(([sku, qty]) => ({ product: products.find((p) => p.sku === sku)!, qty }))
    .filter((l) => Boolean(l.product));
  const subtotal = cartLines.reduce((acc, l) => acc + l.product.mrp_inr * l.qty, 0);
  const totalUnits = cartLines.reduce((acc, l) => acc + l.qty, 0);
  const activeOffer = offers.find((o) => o.offer_id === offerId) || offers[0];

  const previewDiscount = () => {
    if (!activeOffer || subtotal < activeOffer.min_cart_inr) return 0;
    let d = 0;
    if (activeOffer.mechanic === "percent") d = subtotal * activeOffer.discount_pct;
    else if (activeOffer.mechanic === "flat") d = Math.min(activeOffer.flat_off_inr, subtotal * 0.6);
    else if (activeOffer.mechanic === "b2g1" && totalUnits >= 3) {
      const prices = cartLines.flatMap((l) => Array(l.qty).fill(l.product.mrp_inr)).sort((a, b) => a - b);
      d = prices.slice(0, Math.floor(totalUnits / 3)).reduce((a, b) => a + b, 0);
    }
    if (stackExploit) d += subtotal * 0.25;
    return Math.min(d, subtotal);
  };

  const estDisc = previewDiscount();
  const estPct = subtotal > 0 ? (estDisc / subtotal) * 100 : 0;

  const submit = async () => {
    if (cartLines.length === 0) return;
    const res = await onCheckout({
      items: cartLines.map((l) => ({ sku: l.product.sku, qty: l.qty })),
      offer_id: offerId,
      payment_mode: paymentMode,
      stacked_extra_pct: stackExploit ? 0.25 : 0,
      simulate_late_rto: simulateRto,
      customer_segment: segment,
      timing_events: timingEvents,
      session_started_at: sessionStartRef.current,
    });
    setResult(res);
    // Reset stopwatch cleanly for the next simulated customer journey
    sessionStartRef.current = new Date().toISOString();
    setTimingEvents([]);
  };

  return (
    <div className="space-y-5">
      {/* Playful D2C Marquee */}
      <div className="rounded-xl border-[1.5px] border-charcoal bg-charcoal text-limepop overflow-hidden py-2">
        <div className="marquee-track font-mono text-xs tracking-widest uppercase gap-8">
          <span>✦ Hover offers to record real dwell_ms telemetry</span>
          <span>✦ Switch promo pills to capture offer_toggle latency</span>
          <span>✦ Every click fires real Pydantic → Delta → dbt pipeline</span>
          <span>✦ Try stacking a rogue coupon to watch DLQ catch it</span>
          <span>✦ Hover offers to record real dwell_ms telemetry</span>
          <span>✦ Switch promo pills to capture offer_toggle latency</span>
          <span>✦ Every click fires real Pydantic → Delta → dbt pipeline</span>
          <span>✦ Try stacking a rogue coupon to watch DLQ catch it</span>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 items-start">
        {/* Product Grid */}
        <div className="xl:col-span-2 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {products.map((p) => {
            const qty = cart[p.sku] || 0;
            return (
              <div
                key={p.sku}
                onMouseEnter={() => startHover(`pdp_${p.sku}`)}
                onMouseLeave={() => endHover(`pdp_${p.sku}`, offerId, "pdp_price", p.sku)}
                className="card-editorial p-3.5 flex flex-col gap-3"
              >
                <ProductCardArt product={p} />
                <div className="flex-1">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-display font-bold text-sm leading-snug">{p.name}</h3>
                    <span className="font-mono font-semibold text-sm shrink-0 tabular-nums">
                      {formatINR(p.mrp_inr)}
                    </span>
                  </div>
                  <p className="text-xs text-charcoal/65 mt-1 leading-relaxed">{p.subtitle}</p>
                  <div className="flex items-center justify-between text-[10px] font-mono text-charcoal/55 mt-2">
                    <span>{p.hair_types} • {p.volume_label}</span>
                    <span>COGS {formatINR(p.cogs_inr)}</span>
                  </div>
                </div>
                {qty === 0 ? (
                  <button
                    onClick={() => add(p.sku)}
                    className="btn-pop w-full bg-limepop text-charcoal hover:bg-limepop/85 text-xs py-2"
                  >
                    <Plus className="w-3.5 h-3.5" /> Add to Bag
                  </button>
                ) : (
                  <div className="flex items-center justify-between border-[1.5px] border-charcoal rounded-full bg-charcoal text-limepop px-2 py-1">
                    <button onClick={() => sub(p.sku)} className="p-1 hover:opacity-75">
                      <Minus className="w-3.5 h-3.5" />
                    </button>
                    <span className="font-mono text-xs font-semibold tabular-nums">{qty} in bag</span>
                    <button onClick={() => add(p.sku)} className="p-1 hover:opacity-75">
                      <Plus className="w-3.5 h-3.5" />
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Interactive Bag & Pipeline Trigger */}
        <div className="card-editorial p-5 sticky top-20 space-y-4">
          <div className="flex items-center justify-between border-b border-charcoal/15 pb-3">
            <div className="flex items-center gap-2">
              <ShoppingBag className="w-5 h-5" />
              <h2 className="font-display font-bold text-lg">Live Checkout Lab</h2>
            </div>
            <span className="text-xs font-mono px-2 py-0.5 rounded-full bg-periwinkle/50 border border-charcoal">
              {totalUnits} items
            </span>
          </div>

          {/* Live Hover & Decision Stopwatch */}
          <div className="rounded-xl bg-charcoal text-limepop px-3 py-2.5 text-[11px] font-mono space-y-1">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 font-semibold">
                <Timer className="w-3.5 h-3.5" />
                Live Telemetry Stopwatch
              </span>
              <span className="text-cream/70">{timingEvents.length} events queued</span>
            </div>
            <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[10px] text-cream/90 tabular-nums">
              <span>Hovers: <strong className="text-limepop">{hoverCount}</strong></span>
              <span>Dwell: <strong className="text-limepop">{totalDwellSec.toFixed(1)}s</strong></span>
              <span>Toggles: <strong className="text-limepop">{toggleCount}</strong></span>
              <span>
                Hover→Bag:{" "}
                <strong className="text-limepop">
                  {hoverToBagSec !== null ? `${hoverToBagSec.toFixed(1)}s` : "—"}
                </strong>
              </span>
            </div>
          </div>

          {cartLines.length === 0 ? (
            <p className="text-sm text-charcoal/60 py-6 text-center">Add a haircare SKU to fire a live order event.</p>
          ) : (
            <div className="space-y-2 max-h-36 overflow-y-auto pr-1">
              {cartLines.map(({ product, qty }) => (
                <div key={product.sku} className="flex items-center justify-between text-xs">
                  <div className="truncate pr-2">
                    <span className="font-semibold">{product.name}</span>
                    <span className="text-charcoal/55 font-mono ml-1">×{qty}</span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono tabular-nums">{formatINR(product.mrp_inr * qty)}</span>
                    <button
                      onClick={() => setCart((c) => { const n = { ...c }; delete n[product.sku]; return n; })}
                      className="text-charcoal/40 hover:text-coral"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Offer Selector with real hover dwell timers */}
          <div className="space-y-1.5">
            <label className="text-[11px] font-mono uppercase text-charcoal/65">
              Offer Mechanic (hover to measure dwell!)
            </label>
            <div className="grid grid-cols-2 gap-1.5">
              {offers.map((o) => (
                <button
                  key={o.offer_id}
                  onMouseEnter={() => startHover(`off_${o.offer_id}`)}
                  onMouseLeave={() => endHover(`off_${o.offer_id}`, o.offer_id, "badge")}
                  onClick={() => selectOffer(o.offer_id)}
                  className={`text-left px-2.5 py-2 rounded-xl border text-xs transition ${
                    offerId === o.offer_id
                      ? "bg-charcoal text-limepop border-charcoal"
                      : "bg-sand border-charcoal/25 hover:border-charcoal"
                  }`}
                >
                  <div className="font-display font-bold leading-tight">{o.badge}</div>
                  <div className="text-[10px] font-mono opacity-75">{o.offer_code}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Segment + Payment */}
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="text-[11px] font-mono uppercase text-charcoal/65 block mb-1">Shopper Segment</label>
              <select
                value={segment}
                onChange={(e) => setSegment(e.target.value)}
                className="w-full text-xs font-mono border border-charcoal rounded-lg px-2 py-2 bg-white"
              >
                <option value="persuadable">Persuadable</option>
                <option value="sure_thing">Sure Thing</option>
                <option value="bargain_hunter">Bargain Hunter</option>
                <option value="routine_loyalist">Routine Loyalist</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] font-mono uppercase text-charcoal/65 block mb-1">Payment Mode</label>
              <div className="grid grid-cols-2 gap-1">
                {(["prepaid", "cod"] as const).map((m) => (
                  <button
                    key={m}
                    onClick={() => setPaymentMode(m)}
                    className={`text-xs font-mono py-2 rounded-lg border uppercase ${
                      paymentMode === m ? "bg-periwinkle border-charcoal font-bold" : "bg-sand border-charcoal/25"
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Chaos Toggles */}
          <div className="space-y-2 p-3 rounded-xl bg-sand border border-charcoal/20 text-xs">
            <label className="flex items-center justify-between cursor-pointer gap-2">
              <span>Simulate <strong>Late COD RTO (+64h)</strong></span>
              <input
                type="checkbox"
                checked={simulateRto}
                onChange={(e) => setSimulateRto(e.target.checked)}
                className="accent-charcoal w-4 h-4"
              />
            </label>
            <label className="flex items-center justify-between cursor-pointer gap-2">
              <span className="text-coral font-medium">Inject <strong>Coupon-Stack Exploit (+25%)</strong></span>
              <input
                type="checkbox"
                checked={stackExploit}
                onChange={(e) => setStackExploit(e.target.checked)}
                className="accent-coral w-4 h-4"
              />
            </label>
          </div>

          {/* Price Summary */}
          <div className="space-y-1 text-xs font-mono pt-1 border-t border-charcoal/15">
            <div className="flex justify-between">
              <span className="text-charcoal/65">Bag MRP</span>
              <span className="tabular-nums">{formatINR(subtotal)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-charcoal/65">Discount ({estPct.toFixed(1)}%)</span>
              <span className={`tabular-nums ${estPct > 30 ? "text-coral font-bold" : "text-sage"}`}>
                {estDisc > 0 ? `-${formatINR(estDisc)}` : formatINR(0)}
              </span>
            </div>
            {activeOffer?.mechanic === "free_gift" && subtotal >= activeOffer.min_cart_inr && (
              <div className="flex justify-between text-sage">
                <span>Free Mini Flyaway Stick</span>
                <span>COGS {formatINR(activeOffer.free_gift_cogs_inr)}</span>
              </div>
            )}
            <div className="flex justify-between text-sm font-bold pt-1 border-t border-dashed border-charcoal/30">
              <span>Net Paid</span>
              <span className="tabular-nums">{formatINR(Math.max(0, subtotal - estDisc))}</span>
            </div>
          </div>

          <button
            className="btn-pop w-full bg-charcoal text-limepop hover:bg-charcoal/90 py-2.5"
            disabled={busy || cartLines.length === 0}
            onClick={submit}
          >
            <Sparkles className="w-4 h-4" />
            {busy ? "Writing Delta + Running dbt..." : "Place Live Order → Fire Pipeline"}
          </button>

          {result && (
            <div
              className={`p-3 rounded-xl border-[1.5px] text-xs space-y-1 ${
                result.policy_breach_flagged || result.blocked_by_dlq
                  ? "bg-blush/60 border-coral text-charcoal"
                  : "bg-mint/60 border-sage text-charcoal"
              }`}
            >
              <div className="flex items-center gap-1.5 font-display font-bold">
                {result.policy_breach_flagged ? (
                  <>
                    <ShieldAlert className="w-4 h-4 text-coral" />
                    Flagged to Ops Anomalies — Kept in Finance P&amp;L!
                  </>
                ) : result.blocked_by_dlq ? (
                  <>
                    <ShieldAlert className="w-4 h-4 text-coral" />
                    Blocked by Technical DLQ
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="w-4 h-4 text-sage" />
                    Promoted to Silver Delta + Gold Marts
                  </>
                )}
              </div>
              <div className="font-mono text-[11px] opacity-85">
                Order {result.order_id} • Silver +{result.batch.promoted_to_silver} • Policy Breach +{result.batch.policy_breaches_flagged || 0} • DLQ +{result.batch.quarantined_to_dlq}
              </div>
              <div className="font-mono text-[11px] opacity-85">
                {result.policy_breach_flagged
                  ? "Excluded from bandit training, preserved in fct_orders_net_margin!"
                  : `Delta v${result.batch.delta_versions.silver_events} • dbt ${result.dbt?.ok ? "PASS" : "CHECK"}`}
              </div>
              {result.cloud_sync?.enabled && (
                <div className="font-mono text-[10.5px] pt-1 border-t border-charcoal/15 opacity-90">
                  Auto-Triggered → Databricks:{" "}
                  <strong>{result.cloud_sync.databricks?.status}</strong>
                  {result.cloud_sync.databricks?.job_run_id
                    ? ` (#${result.cloud_sync.databricks.job_run_id})`
                    : ""}
                  {" • "}ADLS/ADF:{" "}
                  <strong>{result.cloud_sync.azure_adls?.status}</strong>
                  {" • "}Airflow:{" "}
                  <strong>{result.cloud_sync.airflow?.status}</strong>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
