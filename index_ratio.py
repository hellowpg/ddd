"""
A股指数比值分析 - 双策略对比
============================
计算 创业板指(399006) 与 中证红利(000922) 的点位比值，
同时展示「固定阈值策略」和「历史百分位策略」的结果对比。

数据源: 腾讯行情 API (qt.gtimg.cn) — 公司内网友好
"""

import json
import ssl
import sys
import warnings
from datetime import datetime, timedelta
from typing import Any
from urllib.request import urlopen

ssl._create_default_https_context = ssl._create_unverified_context
warnings.filterwarnings("ignore")


# ═══════════════════════════════════════════════════════════════
#  数据获取
# ═══════════════════════════════════════════════════════════════

def fetch_realtime() -> dict[str, dict[str, Any]]:
    """从腾讯行情 API 获取两个指数实时数据"""
    url = "https://qt.gtimg.cn/q=sz399006,sh000922"
    try:
        with urlopen(url, timeout=15) as r:
            raw = r.read().decode("gbk")
    except Exception as e:
        raise ConnectionError(f"网络请求失败: {e}")

    result = {}
    for line in raw.strip().split("\n"):
        if "=" not in line:
            continue
        value = line.split("=", 1)[1].strip().strip('"').strip(";")
        f = value.split("~")
        if len(f) < 40:
            continue
        code = f[2].strip()
        result[code] = {
            "name": f[1].strip(),
            "code": code,
            "price": float(f[3]),
            "change_pct": float(f[32]) if f[32] else None,
        }
    return result


def fetch_hist_kline(code: str, market: str, start: str, end: str) -> list[list]:
    """获取历史日K线（用于计算历史百分位）"""
    url = (
        "http://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
        f"?param={market}{code},day,{start},{end},1000,qfq"
    )
    try:
        with urlopen(url, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception:
        return []
    for key in ("day", "week"):
        klines = data.get("data", {}).get(f"{market}{code}", {}).get(key, [])
        if klines:
            return klines
    return []


# ═══════════════════════════════════════════════════════════════
#  统计工具
# ═══════════════════════════════════════════════════════════════

def percentile(values: list[float], p: float) -> float:
    """计算百分位数 (p: 0~1)"""
    if not values:
        return 0.0
    s = sorted(values)
    return s[int(p * (len(s) - 1))]


LOWER_BAND = 0.3
UPPER_BAND = 0.7


def signal_for_ratio(ratio: float) -> tuple[str, str]:
    """固定阈值策略 A：返回 (signal文案, band)。"""
    if ratio < LOWER_BAND:
        return "关注创业板机会", "gem"
    if ratio > UPPER_BAND:
        return "关注中证红利机会", "div"
    return "中性区间，建议观望", "neutral"


def build_ratio_series(
    gem_klines: list[list], div_klines: list[list]
) -> tuple[list[str], list[float]]:
    """对齐共同交易日，按日期升序返回 (dates, ratios)。"""
    gem_close = {d[0]: float(d[2]) for d in gem_klines if len(d) >= 3}
    div_close = {d[0]: float(d[2]) for d in div_klines if len(d) >= 3}
    common = sorted(set(gem_close) & set(div_close))
    dates = list(common)
    ratios = [gem_close[d] / div_close[d] for d in common]
    return dates, ratios


def get_ratio_history(days: int = 90, store_path: Any = None) -> dict[str, Any]:
    """拉取近期比值，与本地存储按日期合并后返回全部累计序列。"""
    from ratio_store import load_ratio_store, merge_and_save, series_from_store

    stored = load_ratio_store(store_path)
    end = datetime.now()
    start = end - timedelta(days=days)
    start_str = start.strftime("%Y-%m-%d")
    end_str = end.strftime("%Y-%m-%d")
    gem_k = fetch_hist_kline("399006", "sz", start_str, end_str)
    div_k = fetch_hist_kline("000922", "sh", start_str, end_str)

    fetched_dates: list[str] = []
    fetched_ratios: list[float] = []
    fetch_error: str | None = None
    if not gem_k or not div_k:
        fetch_error = "历史K线获取失败"
    else:
        fetched_dates, fetched_ratios = build_ratio_series(gem_k, div_k)
        if not fetched_dates:
            fetch_error = "无共同交易日"

    if fetched_dates:
        merged = merge_and_save(fetched_dates, fetched_ratios, store_path)
    else:
        merged = stored
        if not merged:
            return {"ok": False, "error": fetch_error or "无历史数据"}

    dates, ratios = series_from_store(merged)
    result: dict[str, Any] = {
        "ok": True,
        "start": dates[0],
        "end": dates[-1],
        "count": len(dates),
        "dates": dates,
        "ratios": ratios,
        "accumulated": True,
        "fetched_count": len(fetched_dates),
    }
    if fetch_error and not fetched_dates:
        result["warning"] = fetch_error + "，已展示本地累计数据"
    return result


def get_latest_snapshot(store_path: Any = None) -> dict[str, Any]:
    """实时行情 + 当前比值 + 策略 A 信号；并把当日比值写入本地累计。"""
    from ratio_store import upsert_ratio_point

    try:
        rt = fetch_realtime()
    except ConnectionError as e:
        return {"ok": False, "error": str(e)}
    gem = rt.get("399006")
    div = rt.get("000922")
    if not gem or not div:
        return {"ok": False, "error": "无法获取指数数据"}
    ratio = gem["price"] / div["price"]
    signal, band = signal_for_ratio(ratio)
    today = datetime.now().strftime("%Y-%m-%d")
    upsert_ratio_point(today, ratio, store_path)
    return {
        "ok": True,
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "gem": gem,
        "div": div,
        "ratio": ratio,
        "signal": signal,
        "band": band,
    }


# ═══════════════════════════════════════════════════════════════
#  主流程
# ═══════════════════════════════════════════════════════════════

def main():
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")

    print("=" * 65)
    print("  创业板指 vs 中证红利  - 双策略对比分析")
    print(f"  数据时间: {now.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 65)

    # ── 1. 获取实时行情 ─────────────────────────────────
    print("\n>>> 获取实时数据...")
    try:
        rt = fetch_realtime()
    except ConnectionError as e:
        print(f"  错误: {e}")
        sys.exit(1)

    gem = rt.get("399006")
    div = rt.get("000922")
    if not gem or not div:
        print("  错误: 无法获取指数数据")
        sys.exit(1)

    ratio = gem["price"] / div["price"]

    # ── 2. 显示行情 ─────────────────────────────────────
    print()
    print("  [指数行情]")
    print("  " + "-" * 55)
    g_c = f"{gem['change_pct']:+.2f}%" if gem["change_pct"] else "N/A"
    d_c = f"{div['change_pct']:+.2f}%" if div["change_pct"] else "N/A"
    print(f"  创业板指({gem['code']}):  {gem['price']:<10.2f}  {g_c}")
    print(f"  中证红利({div['code']}):  {div['price']:<10.2f}  {d_c}")
    print(f"  {'-' * 55}")
    print(f"  点位比值: {gem['price']:.2f} / {div['price']:.2f} = {ratio:.4f}")

    # ── 3. 获取历史数据 ─────────────────────────────────
    print()
    print(">>> 加载历史K线数据(用于百分位计算)...")
    gem_k = fetch_hist_kline("399006", "sz", "2024-01-01", today_str)
    div_k = fetch_hist_kline("000922", "sh", "2024-01-01", today_str)

    hist_ratios: list[float] = []
    hist_note = ""
    if gem_k and div_k:
        common, hist_ratios = build_ratio_series(gem_k, div_k)
        if common:
            p20 = percentile(hist_ratios, 0.2)
            p50 = percentile(hist_ratios, 0.5)
            p80 = percentile(hist_ratios, 0.8)
            hist_note = (
                f"  共 {len(common)} 个交易日\n"
                f"  区间: {min(hist_ratios):.4f} ~ {max(hist_ratios):.4f}\n"
                f"  20%分位={p20:.4f}  中位数={p50:.4f}  80%分位={p80:.4f}"
            )
            print(hist_note)
        else:
            print("  警告: 无共同交易日")
    else:
        print("  警告: 历史K线获取失败")

    # ── 4. 计算策略信号 ─────────────────────────────────
    print()
    print("=" * 65)
    print("  策 略 对 比")
    print("=" * 65)

    # ── 策略A: 固定阈值 ─────────────────────────────────
    sig_a, _ = signal_for_ratio(ratio)

    # ── 策略B: 历史百分位 ───────────────────────────────
    sig_b, p20, p80 = "数据不足", 0.0, 0.0
    if hist_ratios:
        p20 = percentile(hist_ratios, 0.2)
        p80 = percentile(hist_ratios, 0.8)
        if ratio < p20:
            sig_b = f"比值低于20%分位({p20:.4f})，关注创业板机会"
        elif ratio > p80:
            sig_b = f"比值高于80%分位({p80:.4f})，关注中证红利机会"
        else:
            sig_b = f"比值在{p20:.4f}~{p80:.4f}区间，建议观望"

    # ── 输出 ─────────────────────────────────────────────
    print()
    print("  [策略A] 固定阈值")
    print("  " + "-" * 55)
    print(f"  阈值: < 0.3 关注创业板  |  > 0.7 关注红利")
    print(f"  当前比值: {ratio:.4f}  =>  {sig_a}")

    print()
    print("  [策略B] 历史百分位 (推荐)")
    print("  " + "-" * 55)
    if hist_ratios:
        print(f"  阈值: < {p20:.4f}(20%分位) 关注创业板  |  > {p80:.4f}(80%分位) 关注红利")
    print(f"  当前比值: {ratio:.4f}  =>  {sig_b}")

    # ── 信号对比 ─────────────────────────────────────────
    price_conclusion_a = sig_a
    price_conclusion_b = sig_b

    if price_conclusion_a != price_conclusion_b:
        print()
        print("  " + "-" * 55)
        print("  [!] 两种策略结论不同:")
        print(f"      策略A: {sig_a}")
        print(f"      策略B: {sig_b}")
        print(f"      策略A使用固定0.3/0.7(无依据)，策略B基于")
        print(f"      历史数据分布动态判断，建议以策略B为准。")

    # ── 策略说明 ─────────────────────────────────────────
    print()
    print("-" * 65)
    print("  策略说明")
    print("-" * 65)
    print(
        """
  策略A - 固定阈值 (你的原始策略):
    点位比值 < 0.3 → 关注创业板
    点位比值 > 0.7 → 关注中证红利
    0.3 ~ 0.7     → 观望
    问题: 阈值随意设定，与真实历史分布脱节。

  策略B - 历史百分位 (改进建议):
    基于过去 N 个交易日的比值历史分布动态设阈值:
    点位比值 < 20%分位 → 关注创业板
    点位比值 > 80%分位 → 关注中证红利
    20%~80%分位       → 观望
    优势: 阈值随市场环境动态调整，有统计依据。
"""
    )

    # ── 免责声明 ─────────────────────────────────────────
    print("=" * 65)
    print("  免责声明: 以上信号仅基于比值统计规律的历史经验参考，")
    print("  不构成任何投资建议。投资有风险，入市需谨慎。")
    print("=" * 65)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n用户中断。")
        sys.exit(0)
    except Exception as e:
        print(f"\n[错误] {e}")
        sys.exit(1)
