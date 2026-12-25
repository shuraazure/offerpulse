import type {
  LineageResponse,
  OverviewResponse,
  Product,
  StackArtifact,
  TimingEventInput,
  TimingResponse,
  WatchdogResponse,
  Offer,
} from "./types";

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  catalog: () => req<{ products: Product[]; offers: Offer[]; disclaimer: string }>("/api/catalog"),
  overview: () => req<OverviewResponse>("/api/overview"),
  watchdog: () => req<WatchdogResponse>("/api/watchdog"),
  lineage: () => req<LineageResponse>("/api/lineage"),
  timing: () => req<TimingResponse>("/api/timing"),
  stackArtifacts: () => req<{ artifacts: StackArtifact[] }>("/api/stack-artifacts"),
  simulate: (n_sessions = 200, use_bandit_policy = true) =>
    req<any>("/api/simulate", {
      method: "POST",
      body: JSON.stringify({ n_sessions, use_bandit_policy }),
    }),
  checkout: (payload: {
    items: { sku: string; qty: number }[];
    offer_id: string;
    payment_mode: "prepaid" | "cod";
    stacked_extra_pct: number;
    simulate_late_rto: boolean;
    customer_segment: string;
    timing_events?: TimingEventInput[];
    session_started_at?: string;
  }) =>
    req<any>("/api/storefront/checkout", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  chaos: (kind: "duplicate_retry" | "coupon_stack" | "schema_drift" | "negative_price" | "bot_speed" | "late_rto") =>
    req<any>("/api/chaos", {
      method: "POST",
      body: JSON.stringify({ kind }),
    }),
  updateOffer: (
    offer_id: string,
    payload: {
      discount_pct?: number;
      flat_off_inr?: number;
      min_cart_inr?: number;
      commission_rate?: number;
      is_active?: boolean;
      change_reason: string;
    }
  ) =>
    req<any>(`/api/offers/${offer_id}`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  reset: () => req<OverviewResponse>("/api/reset", { method: "POST" }),
};

export const formatINR = (val: number, digits = 0) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  }).format(Number.isFinite(val) ? val : 0);

export const SEG_LABELS: Record<string, { label: string; desc: string; pill: string }> = {
  persuadable: {
    label: "Persuadables",
    desc: "Needs a low-COGS nudge to convert",
    pill: "bg-limepop text-charcoal",
  },
  sure_thing: {
    label: "Sure Things",
    desc: "Buys full price — discounts bleed margin",
    pill: "bg-periwinkle text-charcoal",
  },
  bargain_hunter: {
    label: "Bargain Hunters",
    desc: "Steep promos + high COD RTO risk",
    pill: "bg-blush text-charcoal",
  },
  routine_loyalist: {
    label: "Routine Loyalists",
    desc: "High LTV repeaters who love mini gifts",
    pill: "bg-mint text-charcoal",
  },
};
