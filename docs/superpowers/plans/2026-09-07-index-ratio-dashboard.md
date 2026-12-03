# 指数比值监控页 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用 Flask + Chart.js 单页展示创业板指/中证红利近 3 个月点位比值，支持刷新最新数据，并在图上标出 0.7 / 0.3 阈值与策略信号。

**Architecture:** 在 `index_ratio.py` 抽出可复用计算函数；`app.py` 提供 `/`、`/api/history`、`/api/latest`；`templates/index.html` 负责摘要、刷新按钮与折线图。

**Tech Stack:** Python 3.10+、Flask、Chart.js（CDN）、腾讯行情 API（沿用现有）、pytest（纯函数单测）

## Global Constraints

- 比值 = 创业板指(399006) / 中证红利(000922)
- 固定阈值：上线 0.7、下线 0.3；`band` 取值仅 `gem` | `neutral` | `div`
- 历史窗口：终点为今天，起点约 90 天前
- 前端据响应字段 `ok` 判断成败；失败保留上次成功数据
- 不实现策略 B 前端；CLI `main()` 须继续可用
- 默认监听 `127.0.0.1:5000`
- 未经用户明确要求不要 `git commit`

---

## File Structure

| 路径 | 职责 |
|------|------|
| `index_ratio.py` | 数据获取 + `signal_for_ratio` / `build_ratio_series` / `get_ratio_history` / `get_latest_snapshot`；保留 CLI |
| `app.py` | Flask 应用与两个 JSON API |
| `templates/index.html` | 页面 UI + Chart.js |
| `requirements.txt` | `flask`、`pytest` |
| `tests/test_index_ratio.py` | 纯函数与序列构建单测（mock 网络） |

---

### Task 1: 策略信号与比值序列纯函数

**Files:**
- Create: `tests/test_index_ratio.py`
- Modify: `index_ratio.py`（在 `percentile` 之后、`main` 之前新增函数）
- Create: `requirements.txt`

**Interfaces:**
- Consumes: 无
- Produces:
  - `signal_for_ratio(ratio: float) -> tuple[str, str]` → `(signal, band)`，`band ∈ {"gem","neutral","div"}`
  - `build_ratio_series(gem_klines: list[list], div_klines: list[list]) -> tuple[list[str], list[float]]` → 共同交易日升序 `(dates, ratios)`，K 线元素至少 `[date, open, close, ...]`

- [ ] **Step 1: 写失败单测**

创建 `tests/test_index_ratio.py`：

```python
from index_ratio import signal_for_ratio, build_ratio_series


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
```

- [ ] **Step 2: 跑测确认失败**

Run: `pip install pytest -q && python -m pytest tests/test_index_ratio.py -v`

Expected: FAIL，提示 `cannot import name 'signal_for_ratio'`（或同类 ImportError）

- [ ] **Step 3: 实现纯函数**

在 `index_ratio.py` 的 `percentile` 与 `main` 之间插入：

```python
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
```

将 `main()` 中策略 A 判断改为调用 `signal_for_ratio(ratio)`，保持打印文案一致。

创建 `requirements.txt`：

```
flask>=3.0
pytest>=8.0
```

- [ ] **Step 4: 跑测确认通过**

Run: `python -m pytest tests/test_index_ratio.py -v`

Expected: 全部 PASS

- [ ] **Step 5: Commit（仅当用户要求时执行）**

```bash
git add index_ratio.py tests/test_index_ratio.py requirements.txt
git commit -m "feat: add ratio signal and series helpers"
```

---

### Task 2: 历史与最新快照服务函数

**Files:**
- Modify: `index_ratio.py`
- Modify: `tests/test_index_ratio.py`

**Interfaces:**
- Consumes: `fetch_realtime`、`fetch_hist_kline`、`signal_for_ratio`、`build_ratio_series`
- Produces:
  - `get_ratio_history(days: int = 90) -> dict`：成功含 `ok/start/end/count/dates/ratios`；失败含 `ok/error`
  - `get_latest_snapshot() -> dict`：成功含 `ok/as_of/gem/div/ratio/signal/band`；失败含 `ok/error`

- [ ] **Step 1: 写失败单测（mock 网络）**

追加到 `tests/test_index_ratio.py`：

```python
from datetime import datetime
from unittest.mock import patch

from index_ratio import get_ratio_history, get_latest_snapshot


def test_get_ratio_history_ok():
    gem_k = [["2026-06-10", "1", "210"], ["2026-07-10", "1", "220"]]
    div_k = [["2026-06-10", "1", "420"], ["2026-07-10", "1", "440"]]
    with patch("index_ratio.fetch_hist_kline", side_effect=[gem_k, div_k]):
        result = get_ratio_history(days=90)
    assert result["ok"] is True
    assert result["count"] == 2
    assert len(result["dates"]) == len(result["ratios"]) == 2
    assert result["ratios"][0] == 0.5


def test_get_ratio_history_fail_empty():
    with patch("index_ratio.fetch_hist_kline", return_value=[]):
        result = get_ratio_history(days=90)
    assert result["ok"] is False
    assert "error" in result


def test_get_latest_snapshot_ok():
    rt = {
        "399006": {"name": "创业板指", "code": "399006", "price": 210.0, "change_pct": 1.0},
        "000922": {"name": "中证红利", "code": "000922", "price": 420.0, "change_pct": -0.5},
    }
    with patch("index_ratio.fetch_realtime", return_value=rt):
        result = get_latest_snapshot()
    assert result["ok"] is True
    assert result["ratio"] == 0.5
    assert result["band"] == "neutral"
    assert result["gem"]["price"] == 210.0
    assert "as_of" in result


def test_get_latest_snapshot_missing():
    with patch("index_ratio.fetch_realtime", return_value={}):
        result = get_latest_snapshot()
    assert result["ok"] is False
```

- [ ] **Step 2: 跑测确认新用例失败**

Run: `python -m pytest tests/test_index_ratio.py::test_get_ratio_history_ok tests/test_index_ratio.py::test_get_latest_snapshot_ok -v`

Expected: FAIL，无法导入 `get_ratio_history` / `get_latest_snapshot`

- [ ] **Step 3: 实现服务函数**

在 `index_ratio.py` 中 `build_ratio_series` 之后添加：

```python
def get_ratio_history(days: int = 90) -> dict[str, Any]:
    """近 days 天共同交易日比值序列。"""
    end = datetime.now()
    start = end.fromtimestamp(end.timestamp())  # placeholder — 用下面正确写法
```

**正确实现（整段替换上伪代码）：**

```python
from datetime import timedelta  # 若文件顶部尚无则追加到 datetime 导入旁


def get_ratio_history(days: int = 90) -> dict[str, Any]:
    end = datetime.now()
    start = end - timedelta(days=days)
    start_str = start.strftime("%Y-%m-%d")
    end_str = end.strftime("%Y-%m-%d")
    gem_k = fetch_hist_kline("399006", "sz", start_str, end_str)
    div_k = fetch_hist_kline("000922", "sh", start_str, end_str)
    if not gem_k or not div_k:
        return {"ok": False, "error": "历史K线获取失败"}
    dates, ratios = build_ratio_series(gem_k, div_k)
    if not dates:
        return {"ok": False, "error": "无共同交易日"}
    return {
        "ok": True,
        "start": dates[0],
        "end": dates[-1],
        "count": len(dates),
        "dates": dates,
        "ratios": ratios,
    }


def get_latest_snapshot() -> dict[str, Any]:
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
    return {
        "ok": True,
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "gem": gem,
        "div": div,
        "ratio": ratio,
        "signal": signal,
        "band": band,
    }
```

确保文件顶部：`from datetime import datetime, timedelta`。

- [ ] **Step 4: 跑全量相关测**

Run: `python -m pytest tests/test_index_ratio.py -v`

Expected: 全部 PASS

- [ ] **Step 5: Commit（仅当用户要求时执行）**

```bash
git add index_ratio.py tests/test_index_ratio.py
git commit -m "feat: add history and latest snapshot helpers"
```

---

### Task 3: Flask API

**Files:**
- Create: `app.py`
- Create: `templates/.gitkeep`（下一步会写真正 HTML；本任务可先最小模板或占位）

**Interfaces:**
- Consumes: `get_ratio_history`、`get_latest_snapshot`
- Produces:
  - `GET /` → 渲染 `index.html`
  - `GET /api/history` → `jsonify(get_ratio_history(90))`
  - `GET /api/latest` → `jsonify(get_latest_snapshot())`

- [ ] **Step 1: 写 API 冒烟测（Flask test client）**

追加到 `tests/test_index_ratio.py` 或新建 `tests/test_app.py`（推荐新建）：

```python
# tests/test_app.py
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
```

- [ ] **Step 2: 跑测确认失败**

Run: `pip install flask -q && python -m pytest tests/test_app.py -v`

Expected: FAIL，无法导入 `app`

- [ ] **Step 3: 实现 Flask 应用**

创建 `app.py`：

```python
from flask import Flask, jsonify, render_template

from index_ratio import get_latest_snapshot, get_ratio_history

app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/history")
def api_history():
    return jsonify(get_ratio_history(days=90))


@app.get("/api/latest")
def api_latest():
    return jsonify(get_latest_snapshot())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
```

创建临时 `templates/index.html`（下一任务会完整替换）：

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><title>指数比值</title></head>
<body><p>占位</p></body>
</html>
```

- [ ] **Step 4: 跑测确认通过**

Run: `python -m pytest tests/test_app.py tests/test_index_ratio.py -v`

Expected: 全部 PASS

- [ ] **Step 5: Commit（仅当用户要求时执行）**

```bash
git add app.py templates/index.html tests/test_app.py requirements.txt
git commit -m "feat: add Flask history and latest APIs"
```

---

### Task 4: 前端页面（摘要 + 刷新 + 折线与阈值线）

**Files:**
- Modify: `templates/index.html`（完整替换占位）

**Interfaces:**
- Consumes: `GET /api/history`、`GET /api/latest`
- Produces: 可交互监控页

- [ ] **Step 1: 实现完整 `templates/index.html`**

要求（实现时全部落地，不要省略）：

1. 标题：创业板指 vs 中证红利 · 点位比值
2. 摘要区：`#gem-price`、`#div-price`、`#ratio`、`#signal`、`#as-of`；`#signal` 按 `band` 切换 class（`band-gem` / `band-neutral` / `band-div`）
3. 按钮 `#btn-refresh` 文案「获取最新数据」；请求中 `disabled` + 文案改为「加载中…」
4. `#error` 显示错误；成功时不清空上次摘要/图数据
5. Chart.js 4.x CDN；一条比值折线；两条 annotation 或额外 dataset 画 y=0.7、y=0.3（标签「上线 0.7」「下线 0.3」）
6. `DOMContentLoaded` 与按钮点击均调用同一 `refreshAll()`：并行 `fetch('/api/history')` + `fetch('/api/latest')`
7. 页脚免责声明一行

推荐 Chart.js 参考线做法（无需 annotation 插件）：用三条 dataset——比值折线 + 常量数组 `Array(n).fill(0.7)` + `Array(n).fill(0.3)`，后两者 `pointRadius: 0`、虚线 `borderDash: [6, 4]`。

完整文件结构骨架（实现时补全样式与逻辑，保持简洁可读）：

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>创业板指 vs 中证红利 · 点位比值</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root { --bg: #0f1419; --fg: #e7ecf1; --muted: #8b98a5; --line: #3d8bfd; --up: #e85d4c; --down: #3db88c; --card: #1a222c; }
    body { margin: 0; font-family: "Segoe UI", "PingFang SC", sans-serif; background: linear-gradient(160deg, #0f1419, #1a2430); color: var(--fg); min-height: 100vh; }
    main { max-width: 960px; margin: 0 auto; padding: 1.5rem; }
    h1 { font-size: 1.4rem; font-weight: 600; margin: 0 0 1rem; }
    .summary { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 0.75rem; background: var(--card); padding: 1rem; border-radius: 8px; }
    .label { color: var(--muted); font-size: 0.75rem; }
    .value { font-size: 1.1rem; margin-top: 0.25rem; }
    .band-gem { color: var(--down); }
    .band-div { color: var(--up); }
    .band-neutral { color: var(--muted); }
    .toolbar { margin: 1rem 0; display: flex; gap: 0.75rem; align-items: center; }
    button { background: var(--line); color: #fff; border: 0; padding: 0.55rem 1rem; border-radius: 6px; cursor: pointer; font-size: 0.95rem; }
    button:disabled { opacity: 0.6; cursor: not-allowed; }
    .chart-wrap { background: var(--card); padding: 1rem; border-radius: 8px; }
    #error { color: var(--up); min-height: 1.25rem; margin: 0.5rem 0; font-size: 0.9rem; }
    footer { margin-top: 1.5rem; color: var(--muted); font-size: 0.75rem; }
  </style>
</head>
<body>
  <main>
    <h1>创业板指 vs 中证红利 · 点位比值</h1>
    <section class="summary" id="summary">
      <div><div class="label">创业板指</div><div class="value" id="gem-price">—</div></div>
      <div><div class="label">中证红利</div><div class="value" id="div-price">—</div></div>
      <div><div class="label">当前比值</div><div class="value" id="ratio">—</div></div>
      <div><div class="label">策略信号</div><div class="value" id="signal">—</div></div>
      <div><div class="label">数据时间</div><div class="value" id="as-of">—</div></div>
    </section>
    <div class="toolbar">
      <button type="button" id="btn-refresh">获取最新数据</button>
    </div>
    <p id="error"></p>
    <div class="chart-wrap"><canvas id="ratio-chart" height="120"></canvas></div>
    <footer>免责声明：以上信号仅基于比值统计规律的历史经验参考，不构成任何投资建议。投资有风险，入市需谨慎。</footer>
  </main>
  <script>
    let chart;
    const btn = document.getElementById("btn-refresh");
    const errEl = document.getElementById("error");

    function fmtPct(v) {
      if (v == null || Number.isNaN(v)) return "";
      const n = Number(v);
      return ` (${n >= 0 ? "+" : ""}${n.toFixed(2)}%)`;
    }

    function renderLatest(data) {
      document.getElementById("gem-price").textContent =
        `${data.gem.price.toFixed(2)}${fmtPct(data.gem.change_pct)}`;
      document.getElementById("div-price").textContent =
        `${data.div.price.toFixed(2)}${fmtPct(data.div.change_pct)}`;
      document.getElementById("ratio").textContent = data.ratio.toFixed(4);
      const sig = document.getElementById("signal");
      sig.textContent = data.signal;
      sig.className = "value band-" + data.band;
      document.getElementById("as-of").textContent = data.as_of;
    }

    function renderChart(dates, ratios) {
      const upper = dates.map(() => 0.7);
      const lower = dates.map(() => 0.3);
      const cfg = {
        type: "line",
        data: {
          labels: dates,
          datasets: [
            { label: "点位比值", data: ratios, borderColor: "#3d8bfd", tension: 0.15, pointRadius: 0, borderWidth: 2 },
            { label: "上线 0.7", data: upper, borderColor: "#e85d4c", borderDash: [6, 4], pointRadius: 0, borderWidth: 1.5 },
            { label: "下线 0.3", data: lower, borderColor: "#3db88c", borderDash: [6, 4], pointRadius: 0, borderWidth: 1.5 },
          ],
        },
        options: {
          responsive: true,
          interaction: { mode: "index", intersect: false },
          plugins: { legend: { labels: { color: "#e7ecf1" } } },
          scales: {
            x: { ticks: { color: "#8b98a5", maxTicksLimit: 8 }, grid: { color: "rgba(255,255,255,0.06)" } },
            y: { ticks: { color: "#8b98a5" }, grid: { color: "rgba(255,255,255,0.06)" } },
          },
        },
      };
      if (chart) {
        chart.data = cfg.data;
        chart.update();
      } else {
        chart = new Chart(document.getElementById("ratio-chart"), cfg);
      }
    }

    async function refreshAll() {
      errEl.textContent = "";
      btn.disabled = true;
      btn.textContent = "加载中…";
      try {
        const [hRes, lRes] = await Promise.all([fetch("/api/history"), fetch("/api/latest")]);
        const history = await hRes.json();
        const latest = await lRes.json();
        const errors = [];
        if (!history.ok) errors.push(history.error || "历史数据失败");
        else renderChart(history.dates, history.ratios);
        if (!latest.ok) errors.push(latest.error || "最新数据失败");
        else renderLatest(latest);
        if (errors.length) errEl.textContent = errors.join("；");
      } catch (e) {
        errEl.textContent = "请求失败: " + e;
      } finally {
        btn.disabled = false;
        btn.textContent = "获取最新数据";
      }
    }

    btn.addEventListener("click", refreshAll);
    document.addEventListener("DOMContentLoaded", refreshAll);
  </script>
</body>
</html>
```

- [ ] **Step 2: 手动验证**

```bash
pip install -r requirements.txt
python app.py
```

浏览器打开 `http://127.0.0.1:5000/`，检查：

1. 自动出现近 3 个月折线
2. 图例含「上线 0.7」「下线 0.3」且为水平虚线
3. 摘要有两指数、比值、信号、时间
4. 点击「获取最新数据」可刷新且按钮有 loading
5. （可选）断网或改坏 URL 时 `#error` 有文案且旧数据仍在

- [ ] **Step 3: 再跑自动化测试**

Run: `python -m pytest -v`

Expected: 全部 PASS

- [ ] **Step 4: Commit（仅当用户要求时执行）**

```bash
git add templates/index.html
git commit -m "feat: add ratio dashboard UI with threshold lines"
```

---

## Spec Coverage Self-Review

| 规格要求 | 对应任务 |
|----------|----------|
| 近 3 个月比值 | Task 2 `get_ratio_history(90)` + Task 3/4 |
| 获取最新数据按钮 | Task 4 `#btn-refresh` |
| 折线 + 0.7/0.3 | Task 4 Chart datasets |
| 行情 + 策略信号 | Task 1/2/4 |
| Flask + Chart.js | Task 3/4 |
| 错误处理 / 保留上次数据 | Task 4 `refreshAll` |
| CLI 保留 | Task 1 仅重构 `main` 策略 A 调用 |
| 免责声明 | Task 4 footer |
| 启动 `python app.py` :5000 | Task 3 |

无 TBD；函数名跨任务一致：`signal_for_ratio`、`build_ratio_series`、`get_ratio_history`、`get_latest_snapshot`。
