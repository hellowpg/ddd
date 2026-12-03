"""本地累加存储：比值按交易日合并，随刷新不断变长。"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

# 由 Python 写入的 .json 可正常读写（避免编辑器写入的 html/md 被 TSD 加密）
DEFAULT_STORE_PATH = Path(__file__).resolve().parent / "data" / "ratio_history.json"
_LOCK = threading.Lock()


def load_ratio_store(path: Path | None = None) -> dict[str, float]:
    store_path = path or DEFAULT_STORE_PATH
    if not store_path.exists():
        return {}
    try:
        raw = json.loads(store_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    points = raw.get("points", raw) if isinstance(raw, dict) else {}
    if not isinstance(points, dict):
        return {}
    result: dict[str, float] = {}
    for date, ratio in points.items():
        try:
            result[str(date)] = float(ratio)
        except (TypeError, ValueError):
            continue
    return result


def save_ratio_store(points: dict[str, float], path: Path | None = None) -> None:
    store_path = path or DEFAULT_STORE_PATH
    store_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "points": {d: points[d] for d in sorted(points)},
    }
    store_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def merge_ratio_points(
    stored: dict[str, float], dates: list[str], ratios: list[float]
) -> dict[str, float]:
    merged = dict(stored)
    for date, ratio in zip(dates, ratios):
        merged[date] = float(ratio)
    return merged


def series_from_store(points: dict[str, float]) -> tuple[list[str], list[float]]:
    dates = sorted(points)
    ratios = [points[d] for d in dates]
    return dates, ratios


def replace_ratio_store(points: dict[str, float], path: Path | None = None) -> None:
    with _LOCK:
        save_ratio_store(points, path)


def upsert_ratio_point(
    date: str, ratio: float, path: Path | None = None
) -> dict[str, float]:
    with _LOCK:
        points = load_ratio_store(path)
        points[date] = float(ratio)
        save_ratio_store(points, path)
        return dict(points)


def merge_and_save(
    dates: list[str], ratios: list[float], path: Path | None = None
) -> dict[str, float]:
    """在锁内重新加载后合并写入，避免并行刷新丢点。"""
    with _LOCK:
        stored = load_ratio_store(path)
        merged = merge_ratio_points(stored, dates, ratios)
        save_ratio_store(merged, path)
        return dict(merged)
