from dual_factor import (
    calculate_dual_signal,
    calculate_factor_a,
    calculate_factor_b,
    combine_votes,
)


def test_factor_a_growth_and_dividend():
    assert calculate_factor_a(1.8, 1.9, 2.0)["vote"] == "growth"
    assert calculate_factor_a(1.6, 1.5, 1.4)["vote"] == "dividend"


def test_factor_a_equal_goes_growth():
    r = calculate_factor_a(1.5, 1.5, 1.5)
    # diff=0 < 0.05 → 死区弃权
    assert r["abstain"] is True
    assert r["vote"] is None


def test_factor_a_dead_zone():
    # avg=1.90, m0=1.88, |diff|=0.02 < 0.05
    r = calculate_factor_a(1.88, 1.90, 1.92)
    assert r["abstain"] is True


def test_factor_b_percentiles():
    hist = [1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.4, 2.6, 2.8]
    assert calculate_factor_b(2.8, hist)["vote"] == "dividend"
    assert calculate_factor_b(1.0, hist)["vote"] == "growth"
    mid = calculate_factor_b(1.9, hist)
    assert mid["vote"] is None


def test_combine_agree_and_conflict():
    assert combine_votes("growth", "growth", "dividend")["signal"] == "growth"
    assert combine_votes("growth", "growth", "dividend")["held"] is False
    c = combine_votes("growth", "dividend", "dividend")
    assert c["signal"] == "dividend"
    assert c["held"] is True


def test_a_dead_zone_uses_prev_then_combine():
    # A弃权 → effectiveA=prev=growth；B=growth → 一致执行成长
    dual = calculate_dual_signal(
        1.88, 1.90, 1.92, spread=1.0,
        hist_spreads=[1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.4, 2.6, 2.8],
        prev_signal="growth",
    )
    assert dual["factor_a"]["abstain"] is True
    assert dual["signal"] == "growth"


def test_conflict_holds_prev():
    dual = calculate_dual_signal(
        1.8, 1.9, 2.0,  # A → growth
        spread=2.8,     # B → dividend
        hist_spreads=[1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.4, 2.6, 2.8],
        prev_signal="dividend",
    )
    assert dual["mode"] == "conflict"
    assert dual["signal"] == "dividend"
    assert dual["held"] is True
