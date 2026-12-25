"""Two-Stage Zero-Inflated Thompson Sampling Router (Oracle Benchmark vs Contextual Policy).

Upgrades over a naive single Normal-Normal model:
1. **Two-Stage Posterior (handles ~84% zero-inflated impressions & -₹206 RTO left tail):**
     - Conversion rate:   p ~ Beta(alpha_0 + orders, beta_0 + (impressions - orders))
     - Conditional margin: m | converted=1 ~ Normal(mu_n, sigma_n^2)
     - Expected reward per impression draw: r = p * m
2. **Explicitly separates Oracle Benchmark from Production Contextual Routing:**
     - ``oracle_benchmark`` (`segments`): uses hidden ``segment_truth`` (simulation-only upper
       bound proving Bayesian recovery — NEVER available at inference time in production!).
     - ``contextual_policy``: uses ONLY observable pre-checkout features
       (``returning`` vs ``new_instant`` / ``new_comparing`` / ``new_hesitating``).
3. **Reward Maturity Gate:** consumes ``mart_bandit_training_set``, which excludes immature
   pending COD orders (<120h old) and ``policy_breach_flag = true`` orders to eliminate
   delayed-feedback bias!
"""

from __future__ import annotations

from typing import Any

import numpy as np

from offerpulse.simulator import SEGMENTS, compute_true_expected_margin_table

HOLDOUT_FLOOR_NO_DISCOUNT = 0.10
CONTEXT_BUCKETS = ["returning", "new_instant", "new_comparing", "new_hesitating"]


def _run_two_stage_group(
    group_key: str,
    group_values: list[str],
    rows: list[dict[str, Any]],
    active_ids: list[str],
    rng: np.random.Generator,
    n_mc_samples: int = 2000,
) -> tuple[dict[str, dict[str, float]], list[dict[str, Any]]]:
    """Run Beta-Binomial x Conditional-Normal Thompson Sampling over a grouping column."""
    stats: dict[tuple[str, str], dict[str, float]] = {}
    for row in rows:
        gk = str(row.get(group_key) or "unknown")
        oid = row["offer_id"]
        stats[(gk, oid)] = {
            "impressions": float(row.get("impressions", 0) or 0),
            "orders": float(row.get("orders", 0) or 0),
            "net_margin_total": float(row.get("net_margin_total_inr", 0) or 0),
            "cond_margin_mean": float(row.get("cond_margin_mean_inr", 350.0) or 350.0),
            "cond_margin_std": float(row.get("cond_margin_std_inr", 320.0) or 320.0),
            "cvr": float(row.get("cvr", 0) or 0),
        }

    # Weakly informative priors
    alpha0, beta0 = 1.5, 8.5          # Prior CVR ≈ 15%
    cond_mu0, cond_var0 = 360.0, 220.0 ** 2

    policy_probs: dict[str, dict[str, float]] = {}
    cards: list[dict[str, Any]] = []

    for gval in group_values:
        post_means: dict[str, float] = {}
        post_cvrs: dict[str, float] = {}
        post_cond_means: dict[str, float] = {}
        samples = np.zeros((len(active_ids), n_mc_samples), dtype=float)

        for idx, oid in enumerate(active_ids):
            st = stats.get((gval, oid), {})
            n = st.get("impressions", 0.0)
            k = min(st.get("orders", 0.0), n)
            non_conv = max(0.0, n - k)

            # Stage 1: Beta-Binomial posterior on conversion probability p
            a_n = alpha0 + k
            b_n = beta0 + non_conv
            p_samples = rng.beta(a_n, b_n, size=n_mc_samples)
            post_cvr = a_n / (a_n + b_n)

            # Stage 2: Normal-Normal posterior on conditional net margin m | converted=1
            obs_var = max(st.get("cond_margin_std", 320.0) ** 2, 16000.0)
            obs_mean = st.get("cond_margin_mean", cond_mu0) if k > 0 else cond_mu0
            post_var = 1.0 / ((1.0 / cond_var0) + (k / obs_var))
            post_mu = post_var * ((cond_mu0 / cond_var0) + (k * obs_mean / obs_var))
            post_std = float(np.sqrt(post_var))
            m_samples = rng.normal(loc=post_mu, scale=post_std, size=n_mc_samples)

            expected_imp = p_samples * m_samples
            samples[idx] = expected_imp
            post_cvrs[oid] = round(post_cvr, 4)
            post_cond_means[oid] = round(post_mu, 2)
            post_means[oid] = round(post_cvr * post_mu, 2)

        winners = np.argmax(samples, axis=0)
        raw_probs = {oid: float(np.mean(winners == idx)) for idx, oid in enumerate(active_ids)}

        # Enforce 10% holdout floor on NO_DISCOUNT for continuous causal uplift measurement
        alloc: dict[str, float] = {}
        if "NO_DISCOUNT" in raw_probs:
            rem = 1.0 - HOLDOUT_FLOOR_NO_DISCOUNT
            raw_no_ctrl = sum(v for k, v in raw_probs.items() if k != "NO_DISCOUNT")
            alloc["NO_DISCOUNT"] = round(
                HOLDOUT_FLOOR_NO_DISCOUNT + rem * (raw_probs["NO_DISCOUNT"] / max(1.0, sum(raw_probs.values()))),
                4,
            )
            scale = (1.0 - alloc["NO_DISCOUNT"]) / max(raw_no_ctrl, 1e-9)
            for k, v in raw_probs.items():
                if k != "NO_DISCOUNT":
                    alloc[k] = round(v * scale, 4)
        else:
            alloc = {k: round(v, 4) for k, v in raw_probs.items()}

        diff = 1.0 - sum(alloc.values())
        top_key = max(alloc, key=lambda k: alloc[k])
        alloc[top_key] = round(alloc[top_key] + diff, 4)
        policy_probs[gval] = alloc

        bandit_winner = max(post_means, key=lambda k: post_means[k])
        naive_cvr_winner = max(active_ids, key=lambda oid: stats.get((gval, oid), {}).get("cvr", 0.0))
        cards.append(
            {
                "group": gval,
                "bandit_winner": bandit_winner,
                "naive_cvr_winner": naive_cvr_winner,
                "allocation": alloc,
                "posterior_means": post_means,
                "posterior_cvrs": post_cvrs,
                "posterior_cond_margins": post_cond_means,
            }
        )
    return policy_probs, cards


def compute_thompson_allocation(
    oracle_rows: list[dict[str, Any]],
    offers: list[dict[str, Any]],
    contextual_rows: list[dict[str, Any]] | None = None,
    n_mc_samples: int = 2000,
    seed: int = 7,
) -> dict[str, Any]:
    """Compute both the observable Contextual Policy and the Oracle (`segment_truth`) Benchmark."""
    rng = np.random.default_rng(seed)
    active_ids = [o["offer_id"] for o in offers if o.get("is_active", True)]
    if not active_ids:
        active_ids = [o["offer_id"] for o in offers]

    # 1. Oracle benchmark (uses hidden segment_truth — simulation-only upper bound!)
    oracle_probs, oracle_cards = _run_two_stage_group(
        "segment_truth", SEGMENTS, oracle_rows, active_ids, rng, n_mc_samples=n_mc_samples
    )
    truth_table = compute_true_expected_margin_table(offers)

    matches = 0
    total_regret = 0.0
    naive_cvr_regret = 0.0
    segment_cards: list[dict[str, Any]] = []
    for card in oracle_cards:
        seg = card["group"]
        seg_truth = truth_table.get(seg, {})
        true_winner = max(seg_truth, key=lambda k: seg_truth[k]) if seg_truth else card["bandit_winner"]
        is_exact = card["bandit_winner"] == true_winner
        if is_exact:
            matches += 1
        true_best_val = seg_truth.get(true_winner, 0.0)
        bandit_true_val = seg_truth.get(card["bandit_winner"], 0.0)
        naive_true_val = seg_truth.get(card["naive_cvr_winner"], 0.0)
        regret = round(max(0.0, true_best_val - bandit_true_val), 2)
        naive_regret = round(max(0.0, true_best_val - naive_true_val), 2)
        total_regret += regret
        naive_cvr_regret += naive_regret
        segment_cards.append(
            {
                "segment": seg,
                "bandit_winner": card["bandit_winner"],
                "true_winner": true_winner,
                "naive_cvr_winner": card["naive_cvr_winner"],
                "recovered_ground_truth": is_exact,
                "expected_margin_inr": bandit_true_val,
                "true_best_margin_inr": true_best_val,
                "regret_per_imp_inr": regret,
                "naive_cvr_regret_inr": naive_regret,
                "allocation": card["allocation"],
                "posterior_means": card["posterior_means"],
                "posterior_cvrs": card["posterior_cvrs"],
                "posterior_cond_margins": card["posterior_cond_margins"],
            }
        )

    # 2. Deployable contextual policy (STRICTLY observable features — zero leakage!)
    ctx_probs: dict[str, dict[str, float]] = {}
    ctx_cards: list[dict[str, Any]] = []
    if contextual_rows:
        ctx_probs, ctx_cards = _run_two_stage_group(
            "context_bucket", CONTEXT_BUCKETS, contextual_rows, active_ids, rng, n_mc_samples=n_mc_samples
        )

    return {
        "model_family": "two_stage_beta_binomial_x_normal",
        "policy_probs": oracle_probs,  # Oracle probs labeled clearly for simulation benchmarking
        "contextual_policy_probs": ctx_probs,
        "contextual_buckets": ctx_cards,
        "segments": segment_cards,
        "ground_truth_recovery": {
            "label": "Oracle Upper Bound (uses hidden segment_truth — NOT production routing)",
            "exact_matches": matches,
            "total_segments": len(SEGMENTS),
            "recovery_rate": round(matches / len(SEGMENTS), 2),
            "avg_regret_per_imp_inr": round(total_regret / len(SEGMENTS), 2),
            "naive_cvr_avg_regret_inr": round(naive_cvr_regret / len(SEGMENTS), 2),
            "margin_saved_vs_cvr_per_1k_imp_inr": round(
                (naive_cvr_regret - total_regret) / len(SEGMENTS) * 1000.0, 0
            ),
            "holdout_floor_pct": int(HOLDOUT_FLOOR_NO_DISCOUNT * 100),
        },
        "truth_matrix": truth_table,
    }
