from pathlib import Path
from unittest.mock import patch

from index_ratio import (
    build_ratio_series,
    get_latest_snapshot,
    get_ratio_history,
    signal_for_ratio,
)
from ratio_store import load_ratio_store, merge_ratio_points, save_ratio_store


def test_signal_below_lower():
    signal, band = signal_for_ratio(0.29)
    assert band == "gem"
    assert signal == "关注创业板机会"


def test_signal_above_upper():
    signal, band = signal_for_ratio(0.71)
    assert band == "div"
    assert signal == "关注中证红利机会"


def test_signal_neutral_bounds():
    assert signal_for_ratio(0.3)[1] == "neutral"
    assert signal_for_ratio(0.7)[1] == "neutral"
    assert signal_for_ratio(0.5)[0] == "中性区间，建议观望"


def test_build_ratio_series_common_dates_sorted():
    gem = [["2026-01-02", "1", "210"], ["2026-01-03", "1", "220"], ["2026-01-01", "1", "200"]]
    div = [["2026-01-01", "1", "400"], ["2026-01-03", "1", "440"], ["2026-01-02", "1", "420"]]
    dates, ratios = build_ratio_series(gem, div)
    assert dates == ["2026-01-01", "2026-01-02", "2026-01-03"]
    assert ratios == [0.5, 0.5, 0.5]


def test_build_ratio_series_empty_when_no_overlap():
    dates, ratios = build_ratio_series([["2026-01-01", "1", "100"]], [["2026-01-02", "1", "200"]])
    assert dates == []
    assert ratios == []


def test_merge_keeps_old_and_adds_new():
    stored = {"2026-01-01": 0.4, "2026-01-02": 0.5}
    merged = merge_ratio_points(stored, ["2026-01-02", "2026-01-03"], [0.55, 0.6])
    assert merged["2026-01-01"] == 0.4
    assert merged["2026-01-02"] == 0.55
    assert merged["2026-01-03"] == 0.6


def test_get_ratio_history_accumulates(tmp_path: Path):
    store = tmp_path / "ratio_history.json"
    save_ratio_store({"2026-03-01": 0.41}, store)
    gem_k = [["2026-06-10", "1", "210"], ["2026-07-10", "1", "220"]]
    div_k = [["2026-06-10", "1", "420"], ["2026-07-10", "1", "440"]]
    with patch("index_ratio.fetch_hist_kline", side_effect=[gem_k, div_k]):
        result = get_ratio_history(days=90, store_path=store)
    assert result["ok"] is True
    assert result["count"] == 3
    assert result["dates"][0] == "2026-03-01"
    assert result["accumulated"] is True
    assert load_ratio_store(store)["2026-03-01"] == 0.41


def test_get_ratio_history_uses_store_when_fetch_fails(tmp_path: Path):
    store = tmp_path / "ratio_history.json"
    save_ratio_store({"2026-04-01": 0.42}, store)
    with patch("index_ratio.fetch_hist_kline", return_value=[]):
        result = get_ratio_history(days=90, store_path=store)
    assert result["ok"] is True
    assert result["count"] == 1
    assert "warning" in result


def test_get_ratio_history_fail_empty(tmp_path: Path):
    store = tmp_path / "ratio_history.json"
    with patch("index_ratio.fetch_hist_kline", return_value=[]):
        result = get_ratio_history(days=90, store_path=store)
    assert result["ok"] is False
    assert "error" in result


def test_get_latest_snapshot_ok(tmp_path: Path):
    store = tmp_path / "ratio_history.json"
    rt = {
        "399006": {"name": "创业板指", "code": "399006", "price": 210.0, "change_pct": 1.0},
        "000922": {"name": "中证红利", "code": "000922", "price": 420.0, "change_pct": -0.5},
    }
    with patch("index_ratio.fetch_realtime", return_value=rt):
        result = get_latest_snapshot(store_path=store)
    assert result["ok"] is True
    assert result["ratio"] == 0.5
    assert result["band"] == "neutral"
    assert result["gem"]["price"] == 210.0
    assert "as_of" in result
    assert len(load_ratio_store(store)) == 1


def test_get_latest_snapshot_missing():
    with patch("index_ratio.fetch_realtime", return_value={}):
        result = get_latest_snapshot()
    assert result["ok"] is False
