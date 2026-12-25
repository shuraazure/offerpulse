import { useState } from "react";
import {
  ResponsiveContainer,
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
} from "recharts";
import { CheckCircle2, AlertTriangle, TrendingUp, Target, ShieldAlert, Play, RotateCcw } from "lucide-react";
import type { OverviewResponse } from "../types";
import { formatINR, SEG_LABELS } from "../api";

interface Props {
  data: OverviewResponse;
  busy: boolean;
  onSimulate: (n: number) => void;
  onReset: () => void;
}

type MatrixMetric = "margin_per_imp_inr" | "cvr_pct" | "rto_rate_pct" | "repeat_30d_pct";

export function ElasticityCommand({ data, busy, onSimulate, onReset }: Props) {
  const [matrixMetric, setMatrixMetric] = useState<MatrixMetric>("margin_per_imp_inr");
  const [routerMode, setRouterMode] = useState<"contextual" | "oracle">("contextual");
  const { kpis, by_offer, bandit, segment_matrix, tests_summary } = data;
  const gtr = bandit.ground_truth_recovery;
  const bleedPct = kpis.total_discount_inr > 0
    ? Math.round((kpis.bleed_discount_inr / kpis.total_discount_inr) * 100)
    : 0;

  const offerIds = by_offer.map((o) => o.offer_id);
  const segs = ["persuadable", "sure_thing", "bargain_hunter", "routine_loyalist"];

  const lookupCell = (seg: string, oid: string) =>
    segment_matrix.find((r) => r.segment_truth === seg && r.offer_id === oid);

  const cellColor = (metric: MatrixMetric, val: number | undefined, isBest: boolean) => {
    if (val === undefined) return "bg-sand text-charcoal/40";
    if (metric === "rto_rate_pct") {
      if (val >= 16) return "bg-coral/25 text-charcoal border-coral/60";
      if (val >= 8) return "bg-blush/50 text-charcoal";
      return "bg-mint/60 text-charcoal";
    }
    if (isBest) return "bg-limepop text-charcoal font-bold border-charcoal";
    if (metric === "margin_per_imp_inr") {
      if (val >= 110) return "bg-mint/70 text-charcoal";
      if (val >= 60) return "bg-periwinkle/35 text-charcoal";
      return "bg-coral/15 text-charcoal";
    }
    if (val >= 40) return "bg-mint/65 text-charcoal";
    if (val >= 20) return "bg-periwinkle/30 text-charcoal";
    return "bg-sand text-charcoal/80";
  };

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="card-editorial p-5 md:p-6 bg-limepop relative overflow-hidden">
        <div className="relative flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1.5 max-w-2xl">
            <div className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-wider px-2.5 py-1 rounded-full bg-charcoal text-limepop">
              <span>Live Medallion + SCD2 + Bandit Engine</span>
              <span>•</span>
              <span>{tests_summary.passed}/{tests_summary.total} dbt tests green</span>
            </div>
            <h1 className="font-display text-2xl md:text-3xl font-bold tracking-tight">
              Stop optimizing for vanity CVR. Optimize for <span className="underline decoration-2 underline-offset-4">real rupee margin</span>.
            </h1>
            <p className="text-sm text-charcoal/80">
              Watch how flat discounts, creator codes, free minis, and late-arriving COD RTOs actually reshape D2C contribution margin across hidden customer segments.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              className="btn-pop bg-charcoal text-limepop hover:bg-charcoal/90"
              disabled={busy}
              onClick={() => onSimulate(200)}
            >
              <Play className="w-4 h-4 fill-current" />
              {busy ? "Running dbt + Bandit..." : "Simulate +200 Sessions"}
            </button>
            <button
              className="btn-pop bg-white text-charcoal hover:bg-sand"
              disabled={busy}
              onClick={onReset}
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset Seed
            </button>
          </div>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3.5">
        <div className="card-editorial p-4">
          <div className="flex items-center justify-between text-xs font-mono text-charcoal/60">
            <span>NET MARGIN</span>
            <TrendingUp className="w-3.5 h-3.5 text-sage" />
          </div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">{formatINR(kpis.net_margin_inr)}</div>
          <div className="text-xs text-charcoal/70 mt-1 tabular-nums">
            {kpis.total_orders} orders • AOV {formatINR(kpis.avg_order_value_inr)}
          </div>
        </div>

        <div className="card-editorial p-4">
          <div className="flex items-center justify-between text-xs font-mono text-charcoal/60">
            <span>DISCOUNT BLEED</span>
            <AlertTriangle className="w-3.5 h-3.5 text-coral" />
          </div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums text-coral">
            {bleedPct}%
          </div>
          <div className="text-xs text-charcoal/70 mt-1 tabular-nums">
            {formatINR(kpis.bleed_discount_inr)} of {formatINR(kpis.total_discount_inr)}
          </div>
        </div>

        <div className="card-editorial p-4">
          <div className="flex items-center justify-between text-xs font-mono text-charcoal/60">
            <span>RTO CASH BURN</span>
            <ShieldAlert className="w-3.5 h-3.5 text-coral" />
          </div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">{formatINR(kpis.total_rto_loss_inr)}</div>
          <div className="text-xs text-charcoal/70 mt-1 tabular-nums">
            {kpis.rto_rate_pct}% RTO • {kpis.cod_share_pct}% COD
          </div>
        </div>

        <div className="card-editorial p-4">
          <div className="flex items-center justify-between text-xs font-mono text-charcoal/60">
            <span>D30 REPEAT / CVR</span>
            <CheckCircle2 className="w-3.5 h-3.5 text-sage" />
          </div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">{kpis.repeat_30d_pct}%</div>
          <div className="text-xs text-charcoal/70 mt-1 tabular-nums">
            {kpis.overall_cvr_pct}% CVR • {kpis.total_sessions} sessions
          </div>
        </div>

        <div className="card-editorial p-4 bg-periwinkle/35 col-span-2 md:col-span-1">
          <div className="flex items-center justify-between text-xs font-mono text-charcoal/70">
            <span>TRUTH RECOVERY</span>
            <Target className="w-3.5 h-3.5 text-charcoal" />
          </div>
          <div className="font-display text-2xl font-bold mt-1 tabular-nums">
            {gtr.exact_matches}/{gtr.total_segments} segs
          </div>
          <div className="text-xs text-charcoal/80 mt-1 tabular-nums">
            +{formatINR(Math.max(0, gtr.margin_saved_vs_cvr_per_1k_imp_inr))}/1k vs CVR
          </div>
        </div>
      </div>

      {/* Main Chart + Insights */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="card-editorial p-5 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h2 className="font-display text-lg font-bold">The CVR Trap: Margin / Impression vs Conversion %</h2>
              <p className="text-xs text-charcoal/65">
                Bars = true net contribution margin (post-discount, COGS, fees, creator commission &amp; late RTO). Line = CVR %.
              </p>
            </div>
            <div className="flex items-center gap-3 text-xs font-mono">
              <span className="inline-flex items-center gap-1.5">
                <span className="w-3 h-3 rounded bg-charcoal inline-block" /> Margin/Imp (₹)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-3 h-1 rounded bg-coral inline-block" /> CVR %
              </span>
            </div>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={by_offer} margin={{ top: 10, right: 12, left: -6, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E4E2DA" vertical={false} />
                <XAxis
                  dataKey="offer_badge"
                  tick={{ fontSize: 11, fontFamily: "JetBrains Mono", fill: "#1C1C1C" }}
                />
                <YAxis
                  yAxisId="left"
                  tick={{ fontSize: 11, fontFamily: "JetBrains Mono", fill: "#1C1C1C" }}
                  tickFormatter={(v) => `₹${v}`}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  tick={{ fontSize: 11, fontFamily: "JetBrains Mono", fill: "#E85D4A" }}
                  tickFormatter={(v) => `${v}%`}
                />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: "1.5px solid #1C1C1C",
                    boxShadow: "3px 3px 0px #1C1C1C",
                    fontSize: 12,
                  }}
                />
                <ReferenceLine yAxisId="left" y={0} stroke="#1C1C1C" />
                <Bar
                  yAxisId="left"
                  dataKey="margin_per_imp_inr"
                  name="Net Margin / Imp (₹)"
                  fill="#1C1C1C"
                  radius={[6, 6, 0, 0]}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="cvr_pct"
                  name="CVR (%)"
                  stroke="#E85D4A"
                  strokeWidth={3}
                  dot={{ r: 5, fill: "#EBFC68", stroke: "#1C1C1C", strokeWidth: 2 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-editorial p-5 bg-white flex flex-col justify-between gap-4">
          <div>
            <span className="text-[11px] font-mono uppercase tracking-wider px-2 py-0.5 rounded-full bg-sand border border-charcoal">
              Executive Readout
            </span>
            <h2 className="font-display text-lg font-bold mt-2">Why naive promos leak cash</h2>
            <ul className="mt-3 space-y-2.5 text-sm text-charcoal/85">
              <li className="flex gap-2">
                <span className="shrink-0 w-2 h-2 rounded-full bg-limepop border border-charcoal mt-1.5" />
                <span>
                  <strong>Free Mini (low COGS ₹62, MRP ₹249)</strong> beats steep % off on persuadables &amp; loyalists and drives the strongest Day-30 repeat rate.
                </span>
              </li>
              <li className="flex gap-2">
                <span className="shrink-0 w-2 h-2 rounded-full bg-coral border border-charcoal mt-1.5" />
                <span>
                  <strong>Creator 25% + 10% comm</strong> looks great on raw CVR, but double-taxed discounts + bargain-hunter COD RTO crush net margin.
                </span>
              </li>
              <li className="flex gap-2">
                <span className="shrink-0 w-2 h-2 rounded-full bg-periwinkle border border-charcoal mt-1.5" />
                <span>
                  <strong>Sure Things</strong> get a {gtr.holdout_floor_pct}%+ protected holdout floor so OfferPulse spots bleed instead of giving away margin.
                </span>
              </li>
            </ul>
          </div>
          <div className="p-3 rounded-xl bg-sand border border-charcoal/20 text-xs font-mono space-y-1">
            <div className="flex justify-between">
              <span className="text-charcoal/65">Bandit avg regret</span>
              <span className="font-semibold">₹{gtr.avg_regret_per_imp_inr}/imp</span>
            </div>
            <div className="flex justify-between">
              <span className="text-charcoal/65">Naive CVR avg regret</span>
              <span className="font-semibold text-coral">₹{gtr.naive_cvr_avg_regret_inr}/imp</span>
            </div>
            <div className="flex justify-between">
              <span className="text-charcoal/65">Coupon-hunter sessions</span>
              <span className="font-semibold">{kpis.coupon_hunter_sessions}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Thompson Sampling Router Cards */}
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div>
            <h2 className="font-display text-xl font-bold">Two-Stage Thompson Sampling Router (Beta-Binomial × Margin)</h2>
            <span className="text-xs font-mono text-charcoal/65">
              120h RTO maturity gate • policy breaches excluded • {gtr.holdout_floor_pct}% holdout floor
            </span>
          </div>
          <div className="flex gap-1.5">
            <button
              onClick={() => setRouterMode("contextual")}
              className={`text-xs font-mono px-3 py-1.5 rounded-full border border-charcoal ${
                routerMode === "contextual" ? "bg-charcoal text-limepop" : "bg-white hover:bg-limepop/40"
              }`}
            >
              Contextual (No Leakage)
            </button>
            <button
              onClick={() => setRouterMode("oracle")}
              className={`text-xs font-mono px-3 py-1.5 rounded-full border border-charcoal ${
                routerMode === "oracle" ? "bg-charcoal text-limepop" : "bg-white hover:bg-limepop/40"
              }`}
            >
              Oracle Upper Bound
            </button>
          </div>
        </div>
        {routerMode === "contextual" ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {bandit.contextual_buckets.map((ctx) => {
              const allocEntries = Object.entries(ctx.allocation).sort((a, b) => b[1] - a[1]);
              return (
                <div key={ctx.group} className="card-editorial p-4 flex flex-col gap-3">
                  <div className="flex items-start justify-between gap-2">
                    <span className="inline-block text-[11px] font-display font-bold px-2.5 py-0.5 rounded-full border border-charcoal bg-periwinkle/50">
                      {ctx.group.replace("_", " ")}
                    </span>
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-mint border border-sage text-sage">
                      DEPLOYABLE
                    </span>
                  </div>
                  <div className="space-y-1.5">
                    {allocEntries.slice(0, 4).map(([oid, prob]) => (
                      <div key={oid} className="space-y-0.5">
                        <div className="flex justify-between text-[11px] font-mono">
                          <span className={oid === ctx.bandit_winner ? "font-bold" : "text-charcoal/70"}>{oid}</span>
                          <span className="tabular-nums">{Math.round(prob * 100)}%</span>
                        </div>
                        <div className="h-2 rounded-full bg-sand overflow-hidden border border-charcoal/20">
                          <div
                            className={`h-full rounded-full ${oid === ctx.bandit_winner ? "bg-charcoal" : "bg-periwinkle"}`}
                            style={{ width: `${Math.max(2, Math.round(prob * 100))}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="mt-auto pt-2 border-t border-charcoal/15 text-[11px] font-mono flex justify-between">
                    <span className="text-charcoal/60">Router pick</span>
                    <span className="font-semibold">{ctx.bandit_winner}</span>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {bandit.segments.map((seg) => {
            const meta = SEG_LABELS[seg.segment] || { label: seg.segment, desc: "", pill: "bg-sand" };
            const allocEntries = Object.entries(seg.allocation).sort((a, b) => b[1] - a[1]);
            return (
              <div key={seg.segment} className="card-editorial p-4 flex flex-col gap-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className={`inline-block text-[11px] font-display font-bold px-2.5 py-0.5 rounded-full border border-charcoal ${meta.pill}`}>
                      {meta.label}
                    </span>
                    <p className="text-xs text-charcoal/65 mt-1">{meta.desc}</p>
                  </div>
                  {seg.recovered_ground_truth ? (
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-mint border border-sage text-sage shrink-0">
                      MATCH
                    </span>
                  ) : (
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-blush border border-coral text-coral shrink-0">
                      EXPLORING
                    </span>
                  )}
                </div>

                <div className="space-y-1.5">
                  {allocEntries.slice(0, 4).map(([oid, prob]) => (
                    <div key={oid} className="space-y-0.5">
                      <div className="flex justify-between text-[11px] font-mono">
                        <span className={oid === seg.bandit_winner ? "font-bold text-charcoal" : "text-charcoal/70"}>
                          {oid}
                        </span>
                        <span className="tabular-nums">{Math.round(prob * 100)}%</span>
                      </div>
                      <div className="h-2 rounded-full bg-sand overflow-hidden border border-charcoal/20">
                        <div
                          className={`h-full rounded-full ${
                            oid === seg.bandit_winner ? "bg-charcoal" : "bg-periwinkle"
                          }`}
                          style={{ width: `${Math.max(2, Math.round(prob * 100))}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>

                <div className="mt-auto pt-2 border-t border-charcoal/15 text-[11px] font-mono space-y-0.5">
                  <div className="flex justify-between">
                    <span className="text-charcoal/60">Bandit pick</span>
                    <span className="font-semibold">{seg.bandit_winner}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-charcoal/60">Ground truth</span>
                    <span className="font-semibold text-sage">{seg.true_winner}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-charcoal/60">Naive CVR pick</span>
                    <span className={seg.naive_cvr_winner !== seg.true_winner ? "text-coral font-semibold" : "font-semibold"}>
                      {seg.naive_cvr_winner}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
        )}
      </div>

      {/* Segment x Offer Matrix */}
      <div className="card-editorial p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="font-display text-lg font-bold">Segment × Offer Elasticity Matrix</h2>
            <p className="text-xs text-charcoal/65">Yellow cell marks the winner per segment row.</p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(
              [
                ["margin_per_imp_inr", "Margin/Imp (₹)"],
                ["cvr_pct", "CVR %"],
                ["rto_rate_pct", "RTO %"],
                ["repeat_30d_pct", "D30 Repeat %"],
              ] as [MatrixMetric, string][]
            ).map(([m, label]) => (
              <button
                key={m}
                onClick={() => setMatrixMetric(m)}
                className={`text-xs font-mono px-3 py-1.5 rounded-full border border-charcoal transition ${
                  matrixMetric === m ? "bg-charcoal text-limepop" : "bg-sand text-charcoal hover:bg-limepop/40"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs font-mono border-separate border-spacing-1.5">
            <thead>
              <tr>
                <th className="text-left px-2 py-1 text-charcoal/60">SEGMENT</th>
                {offerIds.map((oid) => (
                  <th key={oid} className="text-center px-2 py-1 text-charcoal/80 whitespace-nowrap">
                    {oid}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {segs.map((seg) => {
                const rowVals = offerIds.map((oid) => lookupCell(seg, oid)?.[matrixMetric]);
                const valid = rowVals.filter((v): v is number => v !== undefined);
                const best = matrixMetric === "rto_rate_pct" ? Math.min(...valid) : Math.max(...valid);
                return (
                  <tr key={seg}>
                    <td className="font-display font-semibold text-xs px-2 py-2 whitespace-nowrap">
                      {SEG_LABELS[seg]?.label || seg}
                    </td>
                    {offerIds.map((oid) => {
                      const cell = lookupCell(seg, oid);
                      const v = cell?.[matrixMetric];
                      const display =
                        v === undefined
                          ? "—"
                          : matrixMetric === "margin_per_imp_inr"
                          ? formatINR(v, 0)
                          : `${v.toFixed(1)}%`;
                      return (
                        <td
                          key={oid}
                          className={`text-center px-3 py-2.5 rounded-xl border tabular-nums ${cellColor(
                            matrixMetric,
                            v,
                            v !== undefined && v === best
                          )}`}
                        >
                          <div>{display}</div>
                          {cell && (
                            <div className="text-[10px] opacity-65 mt-0.5">n={cell.impressions}</div>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
