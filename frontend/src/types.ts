export interface Product {
  sku: string;
  name: string;
  subtitle: string;
  category: string;
  role: string;
  mrp_inr: number;
  cogs_inr: number;
  volume_label: string;
  accent_hex: string;
  hair_types: string;
  rating: number;
  art_kind: "stick" | "bottle" | "jar" | "tube" | "duo" | "kit";
}

export interface Offer {
  offer_id: string;
  offer_code: string;
  label: string;
  badge: string;
  mechanic: string;
  discount_pct: number;
  flat_off_inr: number;
  min_cart_inr: number;
  free_gift_sku: string | null;
  free_gift_cogs_inr: number;
  free_gift_mrp_inr: number;
  creator_code: string;
  commission_rate: number;
  is_active: boolean;
  version: number;
  updated_at: string;
  updated_by: string;
  change_reason: string;
}

export interface OfferSummary {
  offer_id: string;
  offer_label: string;
  offer_badge: string;
  mechanic: string;
  impressions: number;
  orders: number;
  cvr_pct: number;
  margin_per_imp_inr: number;
  net_margin_total_inr: number;
  gross_rev_total_inr: number;
  discount_total_inr: number;
  gift_cogs_total_inr: number;
  rto_loss_total_inr: number;
  commission_total_inr: number;
  rto_rate_pct: number;
  cod_share_pct: number;
  repeat_30d_pct: number;
  effective_discount_pct: number;
  avg_uplift_vs_ctrl_inr: number;
}

export interface SegmentMatrixRow {
  segment_truth: string;
  offer_id: string;
  impressions: number;
  orders: number;
  cvr_pct: number;
  margin_per_imp_inr: number;
  uplift_margin_vs_ctrl_inr: number;
  rto_rate_pct: number;
  repeat_30d_pct: number;
  discount_total_inr: number;
  bleed_risk_pct: number;
}

export interface WaterfallRow {
  offer_id: string;
  offer_badge: string;
  orders: number;
  avg_gross_inr: number;
  avg_discount_inr: number;
  avg_ship_rev_inr: number;
  avg_gst_inr: number;
  avg_cogs_inr: number;
  avg_gift_cogs_inr: number;
  avg_fees_inr: number;
  avg_commission_inr: number;
  avg_rto_loss_inr: number;
  avg_net_margin_inr: number;
  avg_pre_rto_margin_inr: number;
  avg_rto_lag_hours: number;
}

export interface BanditSegment {
  segment: string;
  bandit_winner: string;
  true_winner: string;
  naive_cvr_winner: string;
  recovered_ground_truth: boolean;
  expected_margin_inr: number;
  true_best_margin_inr: number;
  regret_per_imp_inr: number;
  naive_cvr_regret_inr: number;
  allocation: Record<string, number>;
  posterior_means: Record<string, number>;
  posterior_stds: Record<string, number>;
}

export interface DeltaTableStat {
  table: string;
  format: string;
  version: number;
  rows: number;
  files: number;
  description: string;
}

export interface OverviewResponse {
  disclaimer: string;
  kpis: {
    total_sessions: number;
    converted_sessions: number;
    overall_cvr_pct: number;
    coupon_hunter_sessions: number;
    avg_failed_coupons: number;
    total_orders: number;
    gross_rev_inr: number;
    total_discount_inr: number;
    net_paid_inr: number;
    total_gst_inr: number;
    net_margin_inr: number;
    total_rto_loss_inr: number;
    rto_rate_pct: number;
    cod_share_pct: number;
    repeat_30d_pct: number;
    bleed_discount_inr: number;
    policy_breach_orders: number;
    immature_pending_orders: number;
    avg_order_value_inr: number;
    dlq_count: number;
  };
  by_offer: OfferSummary[];
  segment_matrix: SegmentMatrixRow[];
  waterfall: WaterfallRow[];
  bandit: {
    model_family: string;
    policy_probs: Record<string, Record<string, number>>;
    contextual_policy_probs: Record<string, Record<string, number>>;
    contextual_buckets: {
      group: string;
      bandit_winner: string;
      naive_cvr_winner: string;
      allocation: Record<string, number>;
      posterior_means: Record<string, number>;
    }[];
    segments: BanditSegment[];
    ground_truth_recovery: {
      label: string;
      exact_matches: number;
      total_segments: number;
      recovery_rate: number;
      avg_regret_per_imp_inr: number;
      naive_cvr_avg_regret_inr: number;
      margin_saved_vs_cvr_per_1k_imp_inr: number;
      holdout_floor_pct: number;
    };
  };
  tests_summary: {
    total: number;
    passed: number;
    warned: number;
    failed: number;
  };
  delta_tables: DeltaTableStat[];
  offers: Offer[];
}

export interface WatchdogResponse {
  delta_tables: DeltaTableStat[];
  dlq_summary: { reason_code: string; count: number }[];
  dlq_rows: {
    dlq_id: string;
    event_id: string;
    reason_code: string;
    error_detail: string;
    raw_payload_json: string;
    quarantined_at: string;
    batch_id: string;
  }[];
  ops_anomalies: {
    order_id: string;
    offer_id: string;
    promo_code_entered: string | null;
    payment_mode: string;
    gross_subtotal_inr: number;
    discount_inr: number;
    effective_discount_pct_display: number;
    net_contribution_margin_inr: number;
    breach_reason: string | null;
    is_unknown_sku: boolean;
    rto_status: string;
    order_ts: string;
  }[];
  scd2_history: {
    offer_id: string;
    offer_code: string;
    label: string;
    mechanic: string;
    discount_pct_display: number;
    flat_off_inr: number;
    min_cart_inr: number;
    free_gift_cogs_inr: number;
    commission_rate: number;
    version: number;
    updated_by: string;
    change_reason: string;
    valid_from: string;
    valid_to: string | null;
    is_current: boolean;
  }[];
  pipeline_runs: {
    run_id: string;
    ran_at: string;
    stage: string;
    status: string;
    rows_processed: number;
    details_json: string;
  }[];
  late_rto_samples: {
    order_id: string;
    offer_id: string;
    payment_mode: string;
    rto_status: string;
    rto_lag_hours: number;
    pre_rto_margin_inr: number;
    final_net_margin_inr: number;
    rto_loss_inr: number;
    order_ts: string;
  }[];
  offers: Offer[];
}

export interface LineageResponse {
  has_manifest: boolean;
  nodes: {
    id: string;
    name: string;
    resource_type: string;
    layer: string;
    description: string;
    materialization: string;
    last_status: string;
    exec_time: number;
  }[];
  edges: { source: string; target: string }[];
  tests: {
    id: string;
    name: string;
    kind: string;
    status: string;
    failures: number | null;
    exec_time: number;
    message: string;
  }[];
  tests_summary: {
    total: number;
    passed: number;
    warned: number;
    failed: number;
  };
  last_dbt_result: { ok: boolean; ran_at?: string } | null;
}

export interface StackArtifact {
  key: string;
  path: string;
  language: string;
  content: string;
}

export interface TimingEventInput {
  event_type: "offer_hover" | "offer_toggle" | "add_to_cart";
  event_ts: string;
  offer_id: string;
  sku?: string;
  dwell_ms?: number;
  hover_element?: "badge" | "coupon_drawer" | "min_cart_bar" | "pdp_price";
  from_offer_id?: string;
}

export interface TimingResponse {
  summary: {
    tracked_sessions: number;
    p50_hover_dwell_sec: number;
    p90_hover_dwell_sec: number;
    p50_hover_to_atc_sec: number;
    p50_atc_to_checkout_sec: number;
    p50_hover_to_order_sec: number;
    p90_hover_to_order_sec: number;
    desktop_hover_events: number;
    mobile_dwell_events: number;
    avg_toggles: number;
  };
  by_offer: {
    offer_id: string;
    offer_badge: string;
    offer_label: string;
    mechanic: string;
    converted: boolean;
    sessions: number;
    avg_hovers: number;
    avg_toggles: number;
    p50_hover_dwell_sec: number;
    p90_hover_dwell_sec: number;
    p50_to_first_hover_sec: number;
    p50_hover_to_atc_sec: number;
    p90_hover_to_atc_sec: number;
    p50_atc_to_checkout_sec: number;
    p90_atc_to_checkout_sec: number;
    p50_hover_to_order_sec: number;
    p90_hover_to_order_sec: number;
  }[];
  by_segment: {
    segment_truth: string;
    sessions: number;
    cvr_pct: number;
    p50_hover_dwell_sec: number;
    p50_hover_to_atc_sec: number;
    p50_atc_to_checkout_sec: number;
    p50_hover_to_order_sec: number;
    avg_toggles: number;
    rto_rate_pct: number | null;
  }[];
  by_hesitation: {
    hesitation_bucket: string;
    sessions: number;
    cvr_pct: number;
    avg_toggles: number;
    p50_hover_to_atc_sec: number;
    p50_hover_to_order_sec: number;
    margin_per_imp_inr: number;
    rto_rate_pct: number | null;
  }[];
  live_sessions: {
    session_id: string;
    offer_id: string;
    segment_truth: string;
    converted: boolean;
    offer_hover_count: number;
    offer_toggle_count: number;
    total_offer_dwell_sec: number;
    time_hover_to_atc_sec: number | null;
    time_hover_to_order_sec: number | null;
    hesitation_bucket: string;
    ended_at: string;
  }[];
}
