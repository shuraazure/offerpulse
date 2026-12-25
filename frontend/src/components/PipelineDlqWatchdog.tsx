import { useState } from "react";
import { ShieldAlert, Zap, Database, History, Layers } from "lucide-react";
import type { WatchdogResponse } from "../types";

interface Props {
  data: WatchdogResponse;
  busy: boolean;
  onChaos: (kind: "duplicate_retry" | "coupon_stack" | "schema_drift" | "negative_price" | "bot_speed" | "late_rto") => Promise<any>;
  onUpdateOffer: (offer_id: string, payload: { discount_pct?: number; min_cart_inr?: number; change_reason: string }) => Promise<any>;
}

export function PipelineDlqWatchdog({ data, busy, onChaos, onUpdateOffer }: Props) {
  const [selectedPayload, setSelectedPayload] = useState<string | null>(null);
  const [chaosNote, setChaosNote] = useState<string | null>(null);
  const [editOfferId, setEditOfferId] = useState<string>("PCT_15");
  const [newPct, setNewPct] = useState<number>(12);
  const [newMinCart, setNewMinCart] = useState<number>(699);
  const [reason, setReason] = useState<string>("Mid-day margin guardrail tightening");

  const runChaos = async (kind: "duplicate_retry" | "coupon_stack" | "schema_drift" | "negative_price" | "bot_speed" | "late_rto", label: string) => {
    const res = await onChaos(kind);
    setChaosNote(
      `${label}: received ${res.batch.received}, promoted ${res.batch.promoted_to_silver}, dupes dropped ${res.batch.duplicates_dropped}, policy breaches flagged ${res.batch.policy_breaches_flagged || 0}, technical DLQ ${res.batch.quarantined_to_dlq} (Delta v${res.batch.delta_versions.silver_events})`
    );
  };

  const submitScd2 = async () => {
    await onUpdateOffer(editOfferId, {
      discount_pct: editOfferId === "PCT_15" || editOfferId === "CREATOR_25" ? newPct / 100 : undefined,
      min_cart_inr: newMinCart,
      change_reason: reason,
    });
    setChaosNote(`SCD Type 2 updated ${editOfferId} — dbt snapshot closed prior row & opened new version!`);
  };

  return (
    <div className="space-y-6">
      {/* Chaos Injector Bar */}
      <div className="card-editorial p-5 bg-charcoal text-cream space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Zap className="w-5 h-5 text-limepop" />
            <h2 className="font-display text-lg font-bold">Chaos Lab — Stress-Test the Pipeline Live</h2>
          </div>
          <span className="text-[11px] font-mono text-limepop">Each button executes real Delta + dbt rebuild</span>
        </div>
        <div className="flex flex-wrap gap-2">
          {(
            [
              ["duplicate_retry", "Duplicate Retry"],
              ["coupon_stack", "Coupon-Stack Exploit"],
              ["schema_drift", "Schema Drift Bot"],
              ["negative_price", "Negative Price"],
              ["bot_speed", "Bot Speed Scraper"],
              ["late_rto", "Flip COD → Late RTO"],
            ] as const
          ).map(([kind, label]) => (
            <button
              key={kind}
              disabled={busy}
              onClick={() => runChaos(kind, label)}
              className="btn-pop bg-limepop text-charcoal hover:bg-white text-xs py-1.5"
            >
              {label}
            </button>
          ))}
        </div>
        {chaosNote && (
          <div className="text-xs font-mono bg-white/10 border border-limepop/50 rounded-xl px-3 py-2 text-limepop">
            {chaosNote}
          </div>
        )}
      </div>

      {/* Delta Lake Table Versions */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {data.delta_tables.map((t) => (
          <div key={t.table} className="card-editorial p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 font-mono text-xs font-bold">
                <Database className="w-4 h-4 text-sage" />
                {t.table}
              </div>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-limepop border border-charcoal">
                v{t.version}
              </span>
            </div>
            <div className="font-display text-2xl font-bold mt-2 tabular-nums">{t.rows.toLocaleString()} rows</div>
            <p className="text-xs text-charcoal/65 mt-1">{t.description}</p>
          </div>
        ))}
      </div>

      {/* SCD Type 2 Offer Editor + Timeline */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="card-editorial p-5 space-y-3">
          <div className="flex items-center gap-2">
            <History className="w-5 h-5" />
            <h2 className="font-display text-lg font-bold">Trigger Real SCD2 Change</h2>
          </div>
          <p className="text-xs text-charcoal/65">
            Edits <code>raw_offers</code> and runs <code>dbt snapshot</code> — past orders stay pinned to the exact promo active at checkout!
          </p>
          <div className="space-y-2.5 text-xs">
            <div>
              <label className="font-mono uppercase text-[10px] text-charcoal/65 block mb-1">Offer ID</label>
              <select
                value={editOfferId}
                onChange={(e) => setEditOfferId(e.target.value)}
                className="w-full border border-charcoal rounded-lg px-2.5 py-2 font-mono bg-white"
              >
                {data.offers.filter((o) => o.offer_id !== "NO_DISCOUNT").map((o) => (
                  <option key={o.offer_id} value={o.offer_id}>
                    {o.offer_id} (v{o.version})
                  </option>
                ))}
              </select>
            </div>
            {(editOfferId === "PCT_15" || editOfferId === "CREATOR_25") && (
              <div>
                <label className="font-mono uppercase text-[10px] text-charcoal/65 block mb-1">
                  Discount % (max 30% guardrail)
                </label>
                <input
                  type="number"
                  min={0}
                  max={30}
                  value={newPct}
                  onChange={(e) => setNewPct(Number(e.target.value))}
                  className="w-full border border-charcoal rounded-lg px-2.5 py-2 font-mono"
                />
              </div>
            )}
            <div>
              <label className="font-mono uppercase text-[10px] text-charcoal/65 block mb-1">Min Cart Threshold (₹)</label>
              <input
                type="number"
                min={0}
                max={3000}
                value={newMinCart}
                onChange={(e) => setNewMinCart(Number(e.target.value))}
                className="w-full border border-charcoal rounded-lg px-2.5 py-2 font-mono"
              />
            </div>
            <div>
              <label className="font-mono uppercase text-[10px] text-charcoal/65 block mb-1">Change Reason</label>
              <input
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="w-full border border-charcoal rounded-lg px-2.5 py-2"
              />
            </div>
            <button
              disabled={busy}
              onClick={submitScd2}
              className="btn-pop w-full bg-periwinkle text-charcoal hover:bg-limepop"
            >
              <Layers className="w-4 h-4" />
              {busy ? "Running dbt snapshot..." : "Commit SCD2 Version"}
            </button>
          </div>
        </div>

        <div className="card-editorial p-5 xl:col-span-2 overflow-x-auto">
          <h2 className="font-display text-lg font-bold mb-3">
            SCD Type 2 Timeline (<code className="text-sm">snapshots.dim_offer_scd2</code>)
          </h2>
          <table className="w-full text-xs font-mono">
            <thead>
              <tr className="text-left text-charcoal/60 border-b border-charcoal/20">
                <th className="py-2 pr-3">OFFER</th>
                <th className="py-2 pr-2">VER</th>
                <th className="py-2 pr-3">RULE</th>
                <th className="py-2 pr-3">VALID FROM</th>
                <th className="py-2 pr-3">VALID TO</th>
                <th className="py-2">STATUS</th>
              </tr>
            </thead>
            <tbody>
              {data.scd2_history.map((r, i) => (
                <tr key={`${r.offer_id}-${r.version}-${i}`} className="border-b border-charcoal/10">
                  <td className="py-2 pr-3 font-semibold">{r.offer_id}</td>
                  <td className="py-2 pr-2">v{r.version}</td>
                  <td className="py-2 pr-3">
                    {r.mechanic === "percent"
                      ? `${r.discount_pct_display}% off`
                      : r.mechanic === "flat"
                      ? `₹${r.flat_off_inr} off`
                      : r.mechanic}
                    {r.min_cart_inr > 0 ? ` ≥₹${r.min_cart_inr}` : ""}
                  </td>
                  <td className="py-2 pr-3 text-[11px]">{r.valid_from.slice(0, 19)}</td>
                  <td className="py-2 pr-3 text-[11px]">{r.valid_to ? r.valid_to.slice(0, 19) : "∞"}</td>
                  <td className="py-2">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] border ${
                        r.is_current ? "bg-limepop border-charcoal font-bold" : "bg-sand border-charcoal/20 text-charcoal/60"
                      }`}
                    >
                      {r.is_current ? "CURRENT" : "CLOSED"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Business Policy Anomalies (Preserved in Finance P&L!) */}
      <div className="card-editorial p-5 space-y-3 bg-limepop/25">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-coral" />
            <h2 className="font-display text-lg font-bold">
              Business Policy Anomalies (<code className="text-sm">mart_ops_anomalies</code>)
            </h2>
          </div>
          <span className="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-white border border-charcoal">
            Kept in Finance P&amp;L • Excluded from bandit training ({data.ops_anomalies.length} orders)
          </span>
        </div>
        <div className="overflow-x-auto max-h-60 overflow-y-auto">
          <table className="w-full text-xs font-mono">
            <thead>
              <tr className="text-left text-charcoal/60 border-b border-charcoal/20">
                <th className="py-2 pr-3">ORDER ID</th>
                <th className="py-2 pr-3">PROMO</th>
                <th className="py-2 pr-3">DISC %</th>
                <th className="py-2 pr-3">NET MARGIN</th>
                <th className="py-2">BREACH REASON</th>
              </tr>
            </thead>
            <tbody>
              {data.ops_anomalies.map((a) => (
                <tr key={a.order_id} className="border-b border-charcoal/10">
                  <td className="py-2 pr-3 font-semibold">{a.order_id}</td>
                  <td className="py-2 pr-3">{a.promo_code_entered || a.offer_id}</td>
                  <td className="py-2 pr-3 text-coral font-bold">{a.effective_discount_pct_display}%</td>
                  <td className="py-2 pr-3">₹{a.net_contribution_margin_inr}</td>
                  <td className="py-2">
                    <span className="px-2 py-0.5 rounded bg-blush border border-coral text-[10px] font-semibold">
                      {a.breach_reason}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Technical Quarantine / DLQ Table */}
      <div className="card-editorial p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-coral" />
            <h2 className="font-display text-lg font-bold">
              Technical Quarantine (<code className="text-sm">bronze.dlq</code>)
            </h2>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {data.dlq_summary.map((s) => (
              <span
                key={s.reason_code}
                className="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-blush border border-coral text-charcoal"
              >
                {s.reason_code}: <strong>{s.count}</strong>
              </span>
            ))}
          </div>
        </div>
        <div className="overflow-x-auto max-h-80 overflow-y-auto">
          <table className="w-full text-xs font-mono">
            <thead>
              <tr className="text-left text-charcoal/60 border-b border-charcoal/20">
                <th className="py-2 pr-3">EVENT ID</th>
                <th className="py-2 pr-3">REASON</th>
                <th className="py-2 pr-3">ERROR DETAIL</th>
                <th className="py-2">RAW</th>
              </tr>
            </thead>
            <tbody>
              {data.dlq_rows.map((row) => (
                <tr key={row.dlq_id} className="border-b border-charcoal/10 hover:bg-sand/60">
                  <td className="py-2 pr-3 font-semibold whitespace-nowrap">{row.event_id}</td>
                  <td className="py-2 pr-3 whitespace-nowrap">
                    <span className="px-2 py-0.5 rounded bg-coral/15 text-coral font-semibold text-[10px]">
                      {row.reason_code}
                    </span>
                  </td>
                  <td className="py-2 pr-3 text-charcoal/80">{row.error_detail}</td>
                  <td className="py-2">
                    <button
                      onClick={() => setSelectedPayload(row.raw_payload_json)}
                      className="underline text-xs hover:text-coral"
                    >
                      JSON
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {selectedPayload && (
          <div className="relative p-3 rounded-xl bg-charcoal text-limepop font-mono text-[11px] overflow-x-auto">
            <button
              onClick={() => setSelectedPayload(null)}
              className="absolute top-2 right-2 text-xs px-2 py-0.5 rounded bg-white/15 text-white"
            >
              Close
            </button>
            <pre>{JSON.stringify(JSON.parse(selectedPayload), null, 2)}</pre>
          </div>
        )}
      </div>
    </div>
  );
}
