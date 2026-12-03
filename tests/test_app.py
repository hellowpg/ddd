from unittest.mock import patch

from app import app


def test_api_history_ok():
    payload = {
        "ok": True,
        "start": "2026-06-10",
        "end": "2026-07-10",
        "count": 2,
        "dates": ["2026-06-10", "2026-07-10"],
        "ratios": [0.5, 0.5],
    }
    with patch("app.get_ratio_history", return_value=payload):
        client = app.test_client()
        resp = client.get("/api/history")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True
    assert data["count"] == 2


def test_api_latest_ok():
    payload = {
        "ok": True,
        "as_of": "2026-09-07 12:00:00",
        "gem": {"code": "399006", "name": "创业板指", "price": 210.0, "change_pct": 1.0},
        "div": {"code": "000922", "name": "中证红利", "price": 420.0, "change_pct": -0.5},
        "ratio": 0.5,
        "signal": "中性区间，建议观望",
        "band": "neutral",
    }
    with patch("app.get_latest_snapshot", return_value=payload):
        client = app.test_client()
        resp = client.get("/api/latest")
    assert resp.status_code == 200
    assert resp.get_json()["band"] == "neutral"
