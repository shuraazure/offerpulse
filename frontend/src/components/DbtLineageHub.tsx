import { useState } from "react";
import { CheckCircle2, XCircle, AlertTriangle, Copy, Check, GitBranch } from "lucide-react";
import type { LineageResponse, StackArtifact } from "../types";

interface Props {
  lineage: LineageResponse;
  artifacts: StackArtifact[];
}

const LAYER_ORDER = ["source", "staging", "snapshot", "intermediate", "marts"];
const LAYER_STYLE: Record<string, string> = {
  source: "bg-sand border-charcoal/60",
  staging: "bg-periwinkle/45 border-charcoal",
  snapshot: "bg-limepop border-charcoal",
  intermediate: "bg-mint/70 border-charcoal",
  marts: "bg-charcoal text-limepop border-charcoal",
};

export function DbtLineageHub({ lineage, artifacts }: Props) {
  const [selectedArt, setSelectedArt] = useState<string>(artifacts[0]?.key || "dbt_scd2");
  const [copied, setCopied] = useState(false);

  const grouped: Record<string, LineageResponse["nodes"]> = {};
  for (const l of LAYER_ORDER) grouped[l] = [];
  for (const n of lineage.nodes) {
    const k = LAYER_ORDER.includes(n.layer) ? n.layer : "marts";
    grouped[k].push(n);
  }

  const active = artifacts.find((a) => a.key === selectedArt) || artifacts[0];
  const copyCode = async () => {
    if (!active) return;
    await navigator.clipboard.writeText(active.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="space-y-6">
      {/* Verified Multi-Engine Proof (Databricks + ADF + Airflow + DuckDB) */}
      <div className="card-editorial p-5 space-y-4 bg-white">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="font-display text-lg font-bold">
              Verified Multi-Engine Runs — Databricks, ADF, Airflow &amp; DuckDB
            </h2>
            <p className="text-xs text-charcoal/70 mt-0.5">
              Same SQL &amp; Delta contracts executed across cloud &amp; local engines. Interactive Chaos/SCD2 buttons use DuckDB + delta-rs (~3s vs ~121s on Serverless SQL) so reviewers get instant clicks with zero exposed cloud tokens.
            </p>
          </div>
          <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-charcoal text-limepop border border-charcoal shrink-0">
            DATABRICKS VERIFIED ✓
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {/* Databricks Free Edition */}
          <div className="rounded-2xl border-[1.5px] border-charcoal bg-charcoal text-cream p-4 space-y-2 shadow-pop-sm">
            <div className="flex items-center justify-between gap-2">
              <span className="font-display font-bold text-sm text-limepop">Databricks Free Edition</span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-limepop text-charcoal font-bold">
                55/55 PASS
              </span>
            </div>
            <div className="text-[11px] font-mono text-cream/90 leading-relaxed">
              <div>Catalog: <span className="text-limepop">offerpulse_dev</span> (Unity Catalog)</div>
              <div>Compute: Serverless Starter Warehouse (2XS)</div>
              <div>Adapter: dbt-databricks 1.13.2 · 121.59s</div>
              <div className="mt-1 pt-1 border-t border-cream/20 text-[10px] text-cream/80">
                1 incremental · 1 SCD2 snapshot · 9 tables · 8 views · 36 tests · 0 errors
              </div>
              <div className="text-[10px] text-cream/70 mt-0.5">
                Schemas: landing · bronze · silver · raw · snapshots · gold
              </div>
            </div>
          </div>

          {/* Azure Data Factory + ADLS Gen2 */}
          <div className="rounded-2xl border-[1.5px] border-charcoal bg-periwinkle/25 p-4 space-y-2 shadow-pop-sm">
            <div className="flex items-center justify-between gap-2">
              <span className="font-display font-bold text-sm">Azure Data Factory + ADLS</span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-white border border-charcoal font-semibold">
                DEPLOYED
              </span>
            </div>
            <div className="text-[11px] font-mono text-charcoal/85 leading-relaxed">
              <div>Factory: <strong>adf-offerpulse-2026</strong> (rg-offerpulse)</div>
              <div>Storage: <strong>stofferpulse2026</strong> (HNS ON)</div>
              <div>Pipeline: pl_metadata_driven_d2c_ingest</div>
              <div className="mt-1 pt-1 border-t border-charcoal/15 text-[10px] text-charcoal/75">
                Lookup → parallel ForEach Copy across 4 D2C feeds (Shopify events, Shiprocket RTO, settlements, offers)
              </div>
            </div>
          </div>

          {/* Apache Airflow */}
          <div className="rounded-2xl border-[1.5px] border-charcoal bg-mint/60 p-4 space-y-2 shadow-pop-sm">
            <div className="flex items-center justify-between gap-2">
              <span className="font-display font-bold text-sm text-charcoal">Apache Airflow (Docker)</span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-sage text-white font-bold">
                7/7 GREEN
              </span>
            </div>
            <div className="text-[11px] font-mono text-charcoal/85 leading-relaxed">
              <div>DAG: <strong>offerpulse_e2e_dag</strong> (@hourly)</div>
              <div>Executor: LocalExecutor + Postgres 16</div>
              <div>Run: scheduled__2026-12-24T16:00:00</div>
              <div className="mt-1 pt-1 border-t border-charcoal/15 text-[10px] text-charcoal/75">
                FileSensor → Bronze/DLQ → &gt;15% spike gate → dbt TaskGroup (snapshot → run → test) → bandit refresh
              </div>
            </div>
          </div>
        </div>

        {/* Cross-DB SQL macro translation proof */}
        <div className="rounded-xl border border-charcoal/20 bg-sand/50 p-3">
          <div className="text-[11px] font-mono font-semibold text-charcoal mb-2">
            Same dbt SQL runs on both engines via <code>macros/cross_db.sql</code>:
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 text-[10.5px] font-mono">
            {[
              ["Last-touch tie-break", "arg_max()", "max_by()"],
              ["p50 / p90 latency", "quantile_cont()", "percentile_approx()"],
              ["Epoch seconds", "epoch()", "unix_timestamp()"],
              ["String cast", "cast(x as varchar)", "cast(x as string)"],
            ].map(([label, ddb, dbx]) => (
              <div key={label} className="bg-white rounded-lg border border-charcoal/15 px-2.5 py-1.5">
                <div className="text-charcoal/60 text-[9.5px]">{label}</div>
                <div className="mt-0.5">
                  <span className="text-charcoal/70">{ddb}</span> → <strong className="text-sage">{dbx}</strong>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Architecture Layer Flow */}
      <div className="card-editorial p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <GitBranch className="w-5 h-5" />
            <h2 className="font-display text-lg font-bold">
              Live dbt Lineage Graph (parsed from <code>target/manifest.json</code>)
            </h2>
          </div>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded-full bg-mint border border-sage text-sage">
            Dual-target SQL: DuckDB (live) + Databricks SQL (Free Edition)
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-5 gap-3 overflow-x-auto">
          {LAYER_ORDER.map((layer) => (
            <div key={layer} className="space-y-2 min-w-[165px]">
              <div className="text-[11px] font-mono uppercase tracking-wider text-charcoal/60 border-b border-charcoal/20 pb-1">
                {layer} ({grouped[layer].length})
              </div>
              {grouped[layer].map((node) => (
                <div
                  key={node.id}
                  title={node.description || node.name}
                  className={`p-2.5 rounded-xl border-[1.5px] text-xs shadow-pop-sm ${LAYER_STYLE[layer]}`}
                >
                  <div className="font-mono font-semibold truncate">{node.name}</div>
                  <div className="flex items-center justify-between text-[10px] opacity-75 mt-1 font-mono">
                    <span>{node.materialization}</span>
                    <span>{node.exec_time > 0 ? `${node.exec_time}s` : node.last_status}</span>
                  </div>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      {/* dbt Test Suite */}
      <div className="card-editorial p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-bold">Automated dbt Quality Gates</h2>
          <div className="flex gap-2 font-mono text-xs">
            <span className="px-2.5 py-0.5 rounded-full bg-mint border border-sage text-sage">
              {lineage.tests_summary.passed} PASS
            </span>
            {lineage.tests_summary.warned > 0 && (
              <span className="px-2.5 py-0.5 rounded-full bg-limepop border border-charcoal">
                {lineage.tests_summary.warned} WARN
              </span>
            )}
            {lineage.tests_summary.failed > 0 && (
              <span className="px-2.5 py-0.5 rounded-full bg-blush border border-coral text-coral">
                {lineage.tests_summary.failed} FAIL
              </span>
            )}
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
          {lineage.tests.map((t) => (
            <div
              key={t.id}
              className="flex items-start justify-between gap-2 p-2.5 rounded-xl border border-charcoal/20 bg-sand/50 text-xs"
            >
              <div className="min-w-0">
                <div className="font-mono font-semibold break-all leading-snug" title={t.name}>{t.name}</div>
                <div className="text-[10px] font-mono text-charcoal/60">
                  {t.kind} test • {t.exec_time}s
                </div>
              </div>
              {t.status === "pass" ? (
                <CheckCircle2 className="w-4 h-4 text-sage shrink-0 mt-0.5" />
              ) : t.status === "warn" ? (
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              ) : (
                <XCircle className="w-4 h-4 text-coral shrink-0 mt-0.5" />
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Repo Artifacts Explorer (Databricks + Airflow + ADF + dbt) */}
      <div className="card-editorial p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-lg font-bold">Full Stack Code Explorer (ADF + Databricks + dbt + Airflow)</h2>
            <p className="text-xs text-charcoal/65">
              Real files directly from the repository — PySpark Databricks notebooks, deployed ADF pipeline JSON, cross-DB dbt SQL macros, and the verified Airflow DAG.
            </p>
          </div>
          <button onClick={copyCode} className="btn-pop bg-sand text-xs py-1.5 px-3">
            {copied ? <Check className="w-3.5 h-3.5 text-sage" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? "Copied" : "Copy"}
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {artifacts.map((a) => (
            <button
              key={a.key}
              onClick={() => setSelectedArt(a.key)}
              className={`text-xs font-mono px-3 py-1.5 rounded-full border border-charcoal transition ${
                selectedArt === a.key ? "bg-charcoal text-limepop" : "bg-white hover:bg-limepop/40"
              }`}
            >
              {a.key}
            </button>
          ))}
        </div>

        {active && (
          <div className="rounded-xl border-[1.5px] border-charcoal overflow-hidden">
            <div className="bg-sand border-b border-charcoal/20 px-3 py-1.5 text-[11px] font-mono text-charcoal/70 flex justify-between">
              <span>{active.path}</span>
              <span className="uppercase">{active.language}</span>
            </div>
            <pre className="bg-charcoal text-cream text-[11.5px] font-mono p-4 overflow-x-auto max-h-96 overflow-y-auto leading-relaxed">
              {active.content}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
