"""Two-stage zero-inflated Thompson Sampling convergence & contextual routing tests."""

from offerpulse.bandit import CONTEXT_BUCKETS, compute_thompson_allocation
from offerpulse.catalog import default_offers
from offerpulse.simulator import SEGMENTS, compute_true_expected_margin_table


def test_two_stage_bandit_recovers_oracle_truth_and_contextual_policy():
    offers = default_offers()
    truth = compute_true_expected_margin_table(offers)

    # Large-sample stats so Beta-Binomial x Conditional-Normal converges cleanly to truth!
    oracle_rows = []
    for seg in SEGMENTS:
        for off in offers:
            oid = off["offer_id"]
            n = 6000
            cvr = 0.45 if oid == "CREATOR_25" else 0.25
            orders = int(n * cvr)
            true_m = truth[seg][oid]
            oracle_rows.append(
                {
                    "segment_truth": seg,
                    "offer_id": oid,
                    "impressions": n,
                    "orders": orders,
                    "net_margin_total_inr": true_m * n,
                    "cond_margin_mean_inr": true_m / cvr,
                    "cond_margin_std_inr": 250.0,
                    "cvr": cvr,
                }
            )

    contextual_rows = []
    for ctx in CONTEXT_BUCKETS:
        for off in offers:
            oid = off["offer_id"]
            contextual_rows.append(
                {
                    "context_bucket": ctx,
                    "offer_id": oid,
                    "impressions": 500,
                    "orders": 100 if oid == "FREE_MINI" else 80,
                    "net_margin_total_inr": 45000.0 if oid == "FREE_MINI" else 20000.0,
                    "cond_margin_mean_inr": 450.0 if oid == "FREE_MINI" else 250.0,
                    "cond_margin_std_inr": 220.0,
                    "cvr": 0.20 if oid == "FREE_MINI" else 0.16,
                }
            )

    res = compute_thompson_allocation(
        oracle_rows, offers, contextual_rows=contextual_rows, n_mc_samples=1500, seed=7
    )
    assert res["model_family"] == "two_stage_beta_binomial_x_normal"
    gtr = res["ground_truth_recovery"]
    assert gtr["exact_matches"] == len(SEGMENTS)
    assert gtr["avg_regret_per_imp_inr"] == 0.0
    assert "Oracle Upper Bound" in gtr["label"]

    # Holdout floor must keep NO_DISCOUNT >= 10% across BOTH oracle & observable policies
    for seg in SEGMENTS:
        assert res["policy_probs"][seg]["NO_DISCOUNT"] >= 0.099
        assert abs(sum(res["policy_probs"][seg].values()) - 1.0) < 0.01
    for ctx in CONTEXT_BUCKETS:
        assert res["contextual_policy_probs"][ctx]["NO_DISCOUNT"] >= 0.099
        assert abs(sum(res["contextual_policy_probs"][ctx].values()) - 1.0) < 0.01
