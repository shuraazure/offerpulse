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
import { Clock, AlertTriangle } from "lucide-react";
import type { OverviewResponse, WatchdogResponse } from "../types";
import { formatINR } from "../api";

interface Props {
  overview: OverviewResponse;
  watchdog: WatchdogResponse | null;
}

export function MarginRtoWaterfall({ overview, watchdog }: Props) {
  const [selectedOffer, setSelectedOffer] = useState<string>(
    overview.waterfall[0]?.offer_id || "FREE_MINI"
  );
  const row = overview.waterfall.find((w) => w.offer_id === selectedOffer) || overview.waterfall[0];

  const negOrZero = (val: number) => (Math.abs(val) < 0.005 ? 0 : -Math.abs(val));
  const steps = row
    ? [
        { label: "Gross MRP", amount: row.avg_gross_inr, kind: "pos" },
        { label: "Shipping Rev", amount: row.avg_ship_rev_inr, kind: "pos" },
        { label: "Discount Given", amount: negOrZero(row.avg_discount_inr), kind: "neg" },
        { label: "18% GST Stripped", amount: negOrZero(row.avg_gst_inr), kind: "neg" },
        { label: "Base COGS", amount: negOrZero(row.avg_cogs_inr), kind: "neg" },
        { label: "Free Gift COGS", amount: negOrZero(row.avg_gift_cogs_inr), kind: "neg" },
        { label: "Ship + PG/COD", amount: negOrZero(row.avg_fees_inr), kind: "neg" },
        { label: "Creator Comm.", amount: negOrZero(row.avg_commission_inr), kind: "neg" },
        { label: "Late RTO Loss", amount: negOrZero(row.avg_rto_loss_inr), kind: "rto" },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Per-order True Margin Waterfall */}
        <div className="card-editorial p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-lg font-bold">True Contribution Margin Waterfall / Order</h2>
              <p className="text-xs text-charcoal/65">Average realized economics per order after late courier RTO webhooks.</p>
            </div>
            <select
              value={selectedOffer}
              onChange={(e) => setSelectedOffer(e.target.value)}
              className="text-xs font-mono border-[1.5px] border-charcoal rounded-full px-3 py-1.5 bg-limepop font-semibold"
            >
              {overview.waterfall.map((w) => (
                <option key={w.offer_id} value={w.offer_id}>
                  {w.offer_id} ({w.orders} orders)
                </option>
              ))}
            </select>
          </div>

          {row && (
            <div className="space-y-2">
              {steps.map((s) => {
                const maxVal = Math.max(row.avg_gross_inr, 1);
                const pct = Math.min(100, (Math.abs(s.amount) / maxVal) * 100);
                return (
                  <div key={s.label} className="grid grid-cols-12 items-center gap-2 text-xs font-mono">
                    <span className="col-span-4 text-charcoal/80">{s.label}</span>
                    <div className="col-span-5 h-5 rounded-md bg-sand overflow-hidden border border-charcoal/15">
                      <div
                        className={`h-full ${
                          s.kind === "pos"
                            ? "bg-charcoal"
                            : s.kind === "rto"
                            ? "bg-coral"
                            : "bg-periwinkle"
                        }`}
                        style={{ width: `${Math.max(s.amount !== 0 ? 3 : 0, pct)}%` }}
                      />
                    </div>
                    <span
                      className={`col-span-3 text-right tabular-nums font-semibold ${
                        s.kind === "rto" && s.amount < 0 ? "text-coral" : ""
                      }`}
                    >
                      {s.amount > 0 ? `+${formatINR(s.amount, 0)}` : formatINR(s.amount === 0 ? 0 : s.amount, 0)}
                    </span>
                  </div>
                );
              })}

              <div className="mt-3 pt-3 border-t-2 border-charcoal flex items-center justify-between">
                <div>
                  <div className="font-display font-bold text-sm">Realized Net Margin / Order</div>
                  <div className="text-[11px] font-mono text-charcoal/60">
                    Pre-RTO (GA4 view): {formatINR(row.avg_pre_rto_margin_inr, 0)} • Avg RTO lag: {row.avg_rto_lag_hours}h
                  </div>
                </div>
                <span className="font-display text-2xl font-bold px-3 py-1 rounded-xl bg-limepop border-[1.5px] border-charcoal tabular-nums">
                  {formatINR(row.avg_net_margin_inr, 0)}
                </span>
              </div>
            </div>
          )}
        </div>

        {/* Pre-RTO vs Post-RTO Illusion Chart */}
        <div className="card-editorial p-5 flex flex-col">
          <div className="mb-3">
            <h2 className="font-display text-lg font-bold">Pre-RTO Illusion vs Post-RTO Reality</h2>
            <p className="text-xs text-charcoal/65">
              Late courier updates (36–120h lag) flip steep-discount COD orders sharply negative via Delta MERGE.
            </p>
          </div>
          <div className="h-72 w-full flex-1">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.waterfall} margin={{ top: 10, right: 10, left: -8, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E4E2DA" vertical={false} />
                <XAxis dataKey="offer_badge" tick={{ fontSize: 10, fontFamily: "JetBrains Mono" }} />
                <YAxis tick={{ fontSize: 11, fontFamily: "JetBrains Mono" }} tickFormatter={(v) => `₹${v}`} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: "1.5px solid #1C1C1C",
                    boxShadow: "3px 3px 0px #1C1C1C",
                    fontSize: 12,
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 11, fontFamily: "JetBrains Mono" }} />
                <Bar dataKey="avg_pre_rto_margin_inr" name="Pre-RTO Margin (Day 0)" fill="#B9C2DE" stroke="#1C1C1C" radius={[5, 5, 0, 0]} />
                <Bar dataKey="avg_net_margin_inr" name="Final Net Margin (Post-RTO)" fill="#1C1C1C" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Late-arriving RTO Table */}
      <div className="card-editorial p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <Clock className="w-5 h-5 text-coral" />
            <h2 className="font-display text-lg font-bold">Late-Arriving COD / RTO Reconciled Orders</h2>
          </div>
          <span className="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-blush border border-coral text-charcoal">
            <AlertTriangle className="w-3 h-3 inline mr-1" />
            COD RTO burns ₹206 • Prepaid RTO burns ₹174 + non-refundable 2% PG fee
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs font-mono">
            <thead>
              <tr className="text-left text-charcoal/60 border-b border-charcoal/20">
                <th className="py-2 pr-3">ORDER ID</th>
                <th className="py-2 pr-3">OFFER</th>
                <th className="py-2 pr-3">MODE</th>
                <th className="py-2 pr-3">WEBHOOK LAG</th>
                <th className="py-2 pr-3 text-right">DAY-0 MARGIN</th>
                <th className="py-2 pr-3 text-right">RTO LOSS</th>
                <th className="py-2 text-right">FINAL MARGIN</th>
              </tr>
            </thead>
            <tbody>
              {(watchdog?.late_rto_samples || []).map((r) => (
                <tr key={r.order_id} className="border-b border-charcoal/10 hover:bg-sand/70">
                  <td className="py-2 pr-3 font-semibold">{r.order_id}</td>
                  <td className="py-2 pr-3">{r.offer_id}</td>
                  <td className="py-2 pr-3 uppercase">{r.payment_mode}</td>
                  <td className="py-2 pr-3 tabular-nums">+{r.rto_lag_hours}h</td>
                  <td className="py-2 pr-3 text-right tabular-nums text-sage">{formatINR(r.pre_rto_margin_inr)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums text-coral">-{formatINR(r.rto_loss_inr)}</td>
                  <td className="py-2 text-right tabular-nums font-bold text-coral">{formatINR(r.final_net_margin_inr)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
