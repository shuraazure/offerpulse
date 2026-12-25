import { useState } from "react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { Timer, MousePointerClick, Smartphone, Activity } from "lucide-react";
import type { TimingResponse } from "../types";
import { formatINR, SEG_LABELS } from "../api";

const BUCKET_LABELS: Record<string, string> = {
  instant_lt3s: "Instant (<3s)",
  comparing_3_10s: "Comparing (3–10s)",
  hesitating_gt10s: "Hesitating (>10s)",
  no_hover: "No Hover",
};

export function DecisionTiming({ data }: { data: TimingResponse }) {
  const [convertedView, setConvertedView] = useState<boolean>(true);
  const { summary, by_offer, by_segment, by_hesitation, live_sessions } = data;

  const filteredOffers = by_offer.filter((r) => r.converted === convertedView);
  const totalInteractions = Math.max(1, summary.desktop_hover_events + summary.mobile_dwell_events);
  const mobilePct = Math.round((summary.mobile_dwell_events / totalInteractions) * 100);

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="card-editorial p-5 bg-periwinkle/35 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div className="space-y-1 max-w-2xl">
          <div className="inline-flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-charcoal text-limepop">
            <Timer className="w-3 h-3" />
            Decision-Latency &amp; Dwell Telemetry
          </div>
          <h1 className="font-display text-2xl font-bold tracking-tight">
            How long shoppers linger on discounts before Add-to-Bag &amp; Order
          </h1>
          <p className="text-xs text-charcoal/80">
            Powered by cross-DB SQL percentiles (<code>p50</code> median &amp; <code>p90</code> tail) so idle open tabs never skew averages.
            Mobile traffic tracks viewport dwell (<code>mobile_viewport</code>) instead of mouse hover.
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0 text-xs font-mono">
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white border-[1.5px] border-charcoal">
            <Smartphone className="w-3.5 h-3.5" />
            {mobilePct}% mobile dwell
          </span>
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-limepop border-[1.5px] border-charcoal">
            <MousePointerClick className="w-3.5 h-3.5" />
            {100 - mobilePct}% desktop hover
          </span>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
        <div className="card-editorial p-4">
          <div className="text-[11px] font-mono text-charcoal/60">P50 OFFER DWELL</div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">{summary.p50_hover_dwell_sec}s</div>
          <div className="text-xs text-charcoal/65 mt-1 tabular-nums">p90: {summary.p90_hover_dwell_sec}s</div>
        </div>
        <div className="card-editorial p-4">
          <div className="text-[11px] font-mono text-charcoal/60">HOVER → ADD TO BAG</div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">{summary.p50_hover_to_atc_sec}s</div>
          <div className="text-xs text-charcoal/65 mt-1">Median decision gap</div>
        </div>
        <div className="card-editorial p-4">
          <div className="text-[11px] font-mono text-charcoal/60">BAG → CHECKOUT</div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">{summary.p50_atc_to_checkout_sec}s</div>
          <div className="text-xs text-charcoal/65 mt-1">Shipping-shock check</div>
        </div>
        <div className="card-editorial p-4 bg-limepop">
          <div className="text-[11px] font-mono text-charcoal/70">HOVER → ORDER</div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">{summary.p50_hover_to_order_sec}s</div>
          <div className="text-xs text-charcoal/75 mt-1 tabular-nums">p90: {summary.p90_hover_to_order_sec}s</div>
        </div>
        <div className="card-editorial p-4 col-span-2 lg:col-span-1">
          <div className="text-[11px] font-mono text-charcoal/60">AVG OFFER TOGGLES</div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">{summary.avg_toggles}</div>
          <div className="text-xs text-charcoal/65 mt-1 tabular-nums">{summary.tracked_sessions} tracked sessions</div>
        </div>
      </div>

      {/* Offer Latency Breakdown Chart */}
      <div className="card-editorial p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-lg font-bold">Median Stage Latency by Offer (<code>p50</code> seconds)</h2>
            <p className="text-xs text-charcoal/65">
              Compare how quickly each promo turns a glance into an Add-to-Bag, Checkout, and Paid Order.
            </p>
          </div>
          <div className="flex gap-1.5">
            {[
              [true, "Converted"],
              [false, "Abandoned"],
            ].map(([val, label]) => (
              <button
                key={String(val)}
                onClick={() => setConvertedView(Boolean(val))}
                className={`text-xs font-mono px-3 py-1.5 rounded-full border border-charcoal transition ${
                  convertedView === val ? "bg-charcoal text-limepop" : "bg-sand hover:bg-limepop/40"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={filteredOffers} margin={{ top: 10, right: 12, left: -8, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E4E2DA" vertical={false} />
              <XAxis dataKey="offer_badge" tick={{ fontSize: 10, fontFamily: "JetBrains Mono" }} />
              <YAxis tick={{ fontSize: 11, fontFamily: "JetBrains Mono" }} tickFormatter={(v) => `${v}s`} />
              <Tooltip
                contentStyle={{
                  borderRadius: 12,
                  border: "1.5px solid #1C1C1C",
                  boxShadow: "3px 3px 0px #1C1C1C",
                  fontSize: 12,
                }}
              />
              <Legend
                wrapperStyle={{ fontSize: 11, fontFamily: "JetBrains Mono", color: "#1C1C1C" }}
                formatter={(value) => <span style={{ color: "#1C1C1C" }}>{value}</span>}
              />
              <Bar dataKey="p50_hover_dwell_sec" name="Offer Dwell (s)" fill="#EBFC68" stroke="#1C1C1C" radius={[4, 4, 0, 0]} />
              <Bar dataKey="p50_hover_to_atc_sec" name="Hover → Bag (s)" fill="#B9C2DE" stroke="#1C1C1C" radius={[4, 4, 0, 0]} />
              <Bar dataKey="p50_atc_to_checkout_sec" name="Bag → Checkout (s)" fill="#1C1C1C" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Segment Timing Fingerprints */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {by_segment.map((s) => {
          const meta = SEG_LABELS[s.segment_truth] || { label: s.segment_truth, desc: "", pill: "bg-sand" };
          return (
            <div key={s.segment_truth} className="card-editorial p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className={`text-[11px] font-display font-bold px-2.5 py-0.5 rounded-full border border-charcoal ${meta.pill}`}>
                  {meta.label}
                </span>
                <span className="text-[10px] font-mono text-charcoal/60">n={s.sessions}</span>
              </div>
              <div className="space-y-1 text-xs font-mono">
                <div className="flex justify-between">
                  <span className="text-charcoal/60">Hover dwell p50</span>
                  <strong className="tabular-nums">{s.p50_hover_dwell_sec}s</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-charcoal/60">Hover → Bag</span>
                  <strong className="tabular-nums">{s.p50_hover_to_atc_sec}s</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-charcoal/60">Bag → Checkout</span>
                  <strong className="tabular-nums">{s.p50_atc_to_checkout_sec}s</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-charcoal/60">Hover → Order</span>
                  <strong className="tabular-nums">{s.p50_hover_to_order_sec}s</strong>
                </div>
                <div className="flex justify-between border-t border-charcoal/15 pt-1 mt-1">
                  <span className="text-charcoal/60">Toggles / RTO</span>
                  <strong className={`tabular-nums ${(s.rto_rate_pct || 0) >= 12 ? "text-coral" : ""}`}>
                    {s.avg_toggles} • {s.rto_rate_pct ?? 0}%
                  </strong>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Hesitation Bucket Impact Table */}
      <div className="card-editorial p-5 space-y-3">
        <div>
          <h2 className="font-display text-lg font-bold">Hesitation Bucket → CVR, RTO &amp; Margin Reality</h2>
          <p className="text-xs text-charcoal/65">
            Longer coupon hovering correlates with promo comparison &amp; higher COD RTO — not a signal to blindly escalate discounts.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs font-mono">
            <thead>
              <tr className="text-left text-charcoal/60 border-b border-charcoal/20">
                <th className="py-2 pr-3">HESITATION BUCKET</th>
                <th className="py-2 pr-3 text-right">SESSIONS</th>
                <th className="py-2 pr-3 text-right">AVG TOGGLES</th>
                <th className="py-2 pr-3 text-right">CVR %</th>
                <th className="py-2 pr-3 text-right">HOVER→BAG</th>
                <th className="py-2 pr-3 text-right">HOVER→ORDER</th>
                <th className="py-2 pr-3 text-right">RTO %</th>
                <th className="py-2 text-right">MARGIN/IMP</th>
              </tr>
            </thead>
            <tbody>
              {by_hesitation.map((h) => (
                <tr key={h.hesitation_bucket} className="border-b border-charcoal/10 hover:bg-sand/60">
                  <td className="py-2.5 pr-3 font-display font-bold">
                    {BUCKET_LABELS[h.hesitation_bucket] || h.hesitation_bucket}
                  </td>
                  <td className="py-2.5 pr-3 text-right tabular-nums">{h.sessions}</td>
                  <td className="py-2.5 pr-3 text-right tabular-nums">{h.avg_toggles}</td>
                  <td className="py-2.5 pr-3 text-right tabular-nums">{h.cvr_pct}%</td>
                  <td className="py-2.5 pr-3 text-right tabular-nums">{h.p50_hover_to_atc_sec}s</td>
                  <td className="py-2.5 pr-3 text-right tabular-nums">{h.p50_hover_to_order_sec}s</td>
                  <td className={`py-2.5 pr-3 text-right tabular-nums ${(h.rto_rate_pct || 0) >= 10 ? "text-coral font-bold" : ""}`}>
                    {h.rto_rate_pct ?? 0}%
                  </td>
                  <td className="py-2.5 text-right tabular-nums font-bold">{formatINR(h.margin_per_imp_inr, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Live Browser Sessions from Storefront Lab */}
      <div className="card-editorial p-5 space-y-3">
        <div className="flex items-center gap-2">
          <Activity className="w-5 h-5 text-sage" />
          <h2 className="font-display text-lg font-bold">Your Live Browser Telemetry (from Storefront Lab)</h2>
        </div>
        {live_sessions.length === 0 ? (
          <p className="text-xs text-charcoal/65 font-mono py-3">
            No live Storefront Lab sessions recorded yet. Visit <strong>Storefront Lab</strong>, hover over 2–3 offer pills, add a SKU, and click <strong>Place Live Order</strong> — your exact millisecond timings will appear here!
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono">
              <thead>
                <tr className="text-left text-charcoal/60 border-b border-charcoal/20">
                  <th className="py-2 pr-3">SESSION</th>
                  <th className="py-2 pr-3">OFFER</th>
                  <th className="py-2 pr-3">HOVERS</th>
                  <th className="py-2 pr-3">TOGGLES</th>
                  <th className="py-2 pr-3">TOTAL DWELL</th>
                  <th className="py-2 pr-3">HOVER→BAG</th>
                  <th className="py-2">HOVER→ORDER</th>
                </tr>
              </thead>
              <tbody>
                {live_sessions.map((ls) => (
                  <tr key={ls.session_id} className="border-b border-charcoal/10">
                    <td className="py-2 pr-3 truncate max-w-[160px]">{ls.session_id}</td>
                    <td className="py-2 pr-3 font-semibold">{ls.offer_id}</td>
                    <td className="py-2 pr-3 tabular-nums">{ls.offer_hover_count}</td>
                    <td className="py-2 pr-3 tabular-nums">{ls.offer_toggle_count}</td>
                    <td className="py-2 pr-3 tabular-nums">{ls.total_offer_dwell_sec}s</td>
                    <td className="py-2 pr-3 tabular-nums">
                      {ls.time_hover_to_atc_sec !== null ? `${ls.time_hover_to_atc_sec}s` : "—"}
                    </td>
                    <td className="py-2 tabular-nums font-bold">
                      {ls.time_hover_to_order_sec !== null ? `${ls.time_hover_to_order_sec}s` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
