"""Dashboard HTML served via render_template_string (avoids TSD-encrypted .html on disk)."""

INDEX_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>创业板指 vs 中证红利 · 点位比值</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root {
      --bg: #0f1419;
      --fg: #e7ecf1;
      --muted: #8b98a5;
      --line: #3d8bfd;
      --up: #e85d4c;
      --down: #3db88c;
      --card: #1a222c;
    }
    body {
      margin: 0;
      font-family: "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      background: linear-gradient(160deg, #0f1419, #1a2430);
      color: var(--fg);
      min-height: 100vh;
    }
    main { max-width: 960px; margin: 0 auto; padding: 1.5rem; }
    h1 { font-size: 1.4rem; font-weight: 600; margin: 0 0 1rem; }
    .summary {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 0.75rem;
      background: var(--card);
      padding: 1rem;
      border-radius: 8px;
    }
    .label { color: var(--muted); font-size: 0.75rem; }
    .value { font-size: 1.1rem; margin-top: 0.25rem; }
    .band-gem { color: var(--down); }
    .band-div { color: var(--up); }
    .band-neutral { color: var(--muted); }
    .toolbar { margin: 1rem 0; display: flex; gap: 0.75rem; align-items: center; flex-wrap: wrap; }
    button {
      background: var(--line);
      color: #fff;
      border: 0;
      padding: 0.55rem 1rem;
      border-radius: 6px;
      cursor: pointer;
      font-size: 0.95rem;
    }
    button:disabled { opacity: 0.6; cursor: not-allowed; }
    a.nav-link {
      color: #f0b429;
      text-decoration: none;
      font-size: 0.9rem;
    }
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
      <a class="nav-link" href="/shibor">SHIBOR 风格助手 →</a>
      <span id="range-info" class="label"></span>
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
            {
              label: "点位比值",
              data: ratios,
              borderColor: "#3d8bfd",
              tension: 0.15,
              pointRadius: 0,
              borderWidth: 2,
            },
            {
              label: "上线 0.7",
              data: upper,
              borderColor: "#e85d4c",
              borderDash: [6, 4],
              pointRadius: 0,
              borderWidth: 1.5,
            },
            {
              label: "下线 0.3",
              data: lower,
              borderColor: "#3db88c",
              borderDash: [6, 4],
              pointRadius: 0,
              borderWidth: 1.5,
            },
          ],
        },
        options: {
          responsive: true,
          interaction: { mode: "index", intersect: false },
          plugins: { legend: { labels: { color: "#e7ecf1" } } },
          scales: {
            x: {
              ticks: { color: "#8b98a5", maxTicksLimit: 8 },
              grid: { color: "rgba(255,255,255,0.06)" },
            },
            y: {
              ticks: { color: "#8b98a5" },
              grid: { color: "rgba(255,255,255,0.06)" },
            },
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

    function renderRange(history) {
      const el = document.getElementById("range-info");
      if (!history || !history.ok) {
        el.textContent = "";
        return;
      }
      el.textContent = `已累计 ${history.count} 个交易日（${history.start} ~ ${history.end}），本地持久保存，不会清掉历史`;
    }

    async function refreshAll() {
      errEl.textContent = "";
      btn.disabled = true;
      btn.textContent = "加载中…";
      try {
        // 先合并近期历史入库，再写入当日实时点，最后再读全量累计用于画图
        const history1 = await (await fetch("/api/history")).json();
        const latest = await (await fetch("/api/latest")).json();
        const history = await (await fetch("/api/history")).json();
        const errors = [];
        const notes = [];
        if (!latest.ok) errors.push(latest.error || "最新数据失败");
        else renderLatest(latest);
        if (!history.ok) errors.push(history.error || "历史数据失败");
        else {
          renderChart(history.dates, history.ratios);
          renderRange(history);
          if (history.warning) notes.push(history.warning);
        }
        if (!history.ok && history1.ok) {
          renderChart(history1.dates, history1.ratios);
          renderRange(history1);
        }
        errEl.textContent = [...errors, ...notes].join("；");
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
"""
