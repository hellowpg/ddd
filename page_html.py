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
    .rules-panel {
      margin-top: 1rem;
      display: grid;
      gap: 0.75rem;
    }
    .rule-card {
      background: var(--card);
      border-radius: 8px;
      padding: 1rem 1.1rem;
      border-left: 3px solid #3d8bfd;
    }
    .rule-card.factor-b { border-left-color: #f0b429; }
    .rule-card.bounds { border-left-color: #3db88c; }
    .rule-card h2 {
      margin: 0 0 0.5rem;
      font-size: 0.95rem;
      font-weight: 600;
    }
    .rule-card ul {
      margin: 0;
      padding-left: 1.1rem;
      color: var(--muted);
      font-size: 0.85rem;
      line-height: 1.7;
    }
    .rule-card li strong { color: var(--fg); font-weight: 600; }
    .conclusion {
      margin-top: 1rem;
      background: linear-gradient(145deg, #1a222c, #152033);
      border: 1px solid #2a3a52;
      border-radius: 10px;
      padding: 1.1rem 1.2rem;
    }
    .conclusion h2 {
      margin: 0 0 0.75rem;
      font-size: 1rem;
      font-weight: 600;
    }
    .conclusion p {
      margin: 0;
      color: var(--muted);
      font-size: 0.92rem;
      line-height: 1.85;
    }
    .conclusion .hl {
      color: #fff;
      font-weight: 700;
      background: rgba(61, 139, 253, 0.22);
      padding: 0.05em 0.35em;
      border-radius: 4px;
    }
    .conclusion .hl-up {
      color: #ffb4a8;
      font-weight: 700;
      background: rgba(232, 93, 76, 0.22);
      padding: 0.05em 0.35em;
      border-radius: 4px;
    }
    .conclusion .hl-down {
      color: #9dffd0;
      font-weight: 700;
      background: rgba(61, 184, 140, 0.22);
      padding: 0.05em 0.35em;
      border-radius: 4px;
    }
    .conclusion .hl-gold {
      color: #ffe09a;
      font-weight: 700;
      background: rgba(240, 180, 41, 0.2);
      padding: 0.05em 0.35em;
      border-radius: 4px;
    }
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
    <div class="chart-wrap">
      <div class="label" style="margin-bottom:0.5rem">点位比值 · 观察带 0.3 / 0.7</div>
      <canvas id="ratio-chart" height="120"></canvas>
    </div>

    <div class="chart-wrap" style="margin-top:1rem">
      <div class="label" style="margin-bottom:0.5rem">因子A · SHIBOR 3M 月末值（边界：三月均值 AVG，死区 AVG±0.05）</div>
      <canvas id="factor-a-chart" height="110"></canvas>
      <p id="factor-a-note" class="label" style="margin:0.5rem 0 0"></p>
    </div>

    <div class="chart-wrap" style="margin-top:1rem">
      <div class="label" style="margin-bottom:0.5rem">因子B · 红利-国债利差（边界：历史 P30 / P70）</div>
      <canvas id="factor-b-chart" height="110"></canvas>
      <p id="factor-b-note" class="label" style="margin:0.5rem 0 0"></p>
    </div>

    <section class="rules-panel" aria-label="双因子规则">
      <div class="rule-card factor-a">
        <h2>因子A · SHIBOR 3M（利率）</h2>
        <ul>
          <li>三月均值 AVG = (本月末 M0 + 上月末 M1 + 上上月末 M2) ÷ 3</li>
          <li><strong>本月末值 ≤ 三月均值</strong> → 成长票</li>
          <li><strong>本月末值 &gt; 三月均值</strong> → 红利票</li>
          <li>等号归属成长（≤ 走成长）</li>
        </ul>
      </div>
      <div class="rule-card factor-b">
        <h2>因子B · 红利-国债利差</h2>
        <ul>
          <li><strong>利差 ≥ 历史 70 分位</strong> → 红利票</li>
          <li><strong>利差 ≤ 历史 30 分位</strong> → 成长票</li>
          <li>位于 30～70 分位中间带 → 因子B弃权</li>
        </ul>
      </div>
      <div class="rule-card bounds">
        <h2>规则边界 · 合成与死区</h2>
        <ul>
          <li><strong>死区</strong>：|本月末值 − 三月均值| &lt; 0.05 → 因子A弃权，沿用上一期仓位</li>
          <li><strong>两票一致</strong> → 执行该方向</li>
          <li><strong>两票打架</strong> → 维持上一期仓位（不换手）</li>
          <li>单边有票、另一边弃权 → 跟随有票一侧；双侧弃权 → 维持上一期</li>
          <li>上图 0.7 / 0.3 为点位比值观察带；风格仓位以双因子合成为准（见 <a class="nav-link" href="/shibor">风格助手</a>）</li>
        </ul>
      </div>
    </section>

    <section class="conclusion" id="conclusion">
      <h2>综合结论</h2>
      <p id="conclusion-text">加载数据后生成结论…</p>
    </section>

    <footer>免责声明：以上信号仅基于比值统计规律的历史经验参考，不构成任何投资建议。投资有风险，入市需谨慎。</footer>
  </main>
  <script>
    let chart, chartA, chartB;
    const btn = document.getElementById("btn-refresh");
    const errEl = document.getElementById("error");
    const DEAD_ZONE = 0.05;

    // 无本机风格助手数据时的兜底样例（与 shibor 页 mock 同量级）
    const FALLBACK_SHIBOR_MONTHS = [
      { month: "2026-06", rate: 1.52 }, { month: "2026-07", rate: 1.56 },
      { month: "2026-08", rate: 1.59 }, { month: "2026-09", rate: 1.55 },
      { month: "2026-10", rate: 1.52 }, { month: "2026-11", rate: 1.56 },
      { month: "2026-12", rate: 1.54 }
    ];
    const FALLBACK_SPREADS = [
      1.15, 1.22, 1.30, 1.28, 1.35, 1.42, 1.50, 1.48, 1.55, 1.62,
      1.70, 1.68, 1.75, 1.82, 1.90, 1.88, 1.95, 2.05, 2.12, 2.08,
      2.00, 1.92, 1.85, 1.78, 1.72, 1.80, 1.88, 1.96, 2.05, 2.15,
      2.22, 2.18, 2.10, 2.02, 1.95, 1.88
    ];

    function fmtPct(v) {
      if (v == null || Number.isNaN(v)) return "";
      const n = Number(v);
      return ` (${n >= 0 ? "+" : ""}${n.toFixed(2)}%)`;
    }

    function percentile(values, p) {
      const s = [...values].filter(Number.isFinite).sort((a, b) => a - b);
      if (!s.length) return 0;
      return s[Math.floor(p * (s.length - 1))];
    }

    function loadFactorASeries() {
      try {
        const store = JSON.parse(localStorage.getItem("shibor_month_ends_v1") || "{}");
        const keys = Object.keys(store).sort();
        if (keys.length >= 3) {
          return keys.map((m) => ({ month: m, rate: Number(store[m].rate) }));
        }
        const cache = JSON.parse(localStorage.getItem("shibor_cache_v1") || "null");
        const ends = cache && cache.data && cache.data.monthEnds;
        if (Array.isArray(ends) && ends.length >= 3) {
          return ends.map((x) => ({ month: x.month, rate: Number(x.rate) }));
        }
      } catch (e) { /* ignore */ }
      return FALLBACK_SHIBOR_MONTHS.slice();
    }

    function loadFactorBSeries() {
      try {
        const stored = JSON.parse(localStorage.getItem("shibor_spread_store_v1") || "null");
        if (stored && Array.isArray(stored.hist) && stored.hist.length >= 3) {
          return {
            hist: stored.hist.map(Number).filter(Number.isFinite),
            now: Number.isFinite(stored.spreadNow) ? stored.spreadNow : null,
            fromStore: true,
          };
        }
      } catch (e) { /* ignore */ }
      return {
        hist: FALLBACK_SPREADS.slice(),
        now: FALLBACK_SPREADS[FALLBACK_SPREADS.length - 1],
        fromStore: false,
      };
    }

    function lineConst(n, v) {
      return Array(n).fill(v);
    }

    function upsertChart(refName, canvasId, cfg) {
      if (refName === "A") {
        if (chartA) { chartA.data = cfg.data; chartA.options = cfg.options; chartA.update(); }
        else chartA = new Chart(document.getElementById(canvasId), cfg);
      } else if (refName === "B") {
        if (chartB) { chartB.data = cfg.data; chartB.options = cfg.options; chartB.update(); }
        else chartB = new Chart(document.getElementById(canvasId), cfg);
      }
    }

    function renderFactorAChart() {
      const series = loadFactorASeries();
      const last3 = series.slice(-3);
      const m2 = last3[0].rate, m1 = last3[1].rate, m0 = last3[2].rate;
      const avg = (m0 + m1 + m2) / 3;
      const labels = series.map((x) => x.month);
      const rates = series.map((x) => x.rate);
      const n = labels.length;
      const note = document.getElementById("factor-a-note");
      const diff = m0 - avg;
      const vote = Math.abs(diff) < DEAD_ZONE ? "死区弃权" : (m0 <= avg ? "成长票" : "红利票");
      const hasLocalA = !!(localStorage.getItem("shibor_month_ends_v1") || localStorage.getItem("shibor_cache_v1"));
      note.textContent =
        `M2=${m2.toFixed(2)} / M1=${m1.toFixed(2)} / M0=${m0.toFixed(2)} · AVG=${avg.toFixed(2)} · |差|=${Math.abs(diff).toFixed(2)} → ${vote}` +
        (hasLocalA ? "" : "（当前为示例数据，可在风格助手获取 SHIBOR 后自动替换）");

      upsertChart("A", "factor-a-chart", {
        type: "line",
        data: {
          labels,
          datasets: [
            {
              label: "SHIBOR 3M 月末",
              data: rates,
              borderColor: "#3d8bfd",
              tension: 0.15,
              pointRadius: 3,
              borderWidth: 2,
            },
            {
              label: "三月均值 AVG",
              data: lineConst(n, avg),
              borderColor: "#f0b429",
              borderDash: [6, 4],
              pointRadius: 0,
              borderWidth: 1.5,
            },
            {
              label: "死区上沿 AVG+0.05",
              data: lineConst(n, avg + DEAD_ZONE),
              borderColor: "rgba(240,180,41,0.55)",
              borderDash: [2, 4],
              pointRadius: 0,
              borderWidth: 1,
            },
            {
              label: "死区下沿 AVG-0.05",
              data: lineConst(n, avg - DEAD_ZONE),
              borderColor: "rgba(240,180,41,0.55)",
              borderDash: [2, 4],
              pointRadius: 0,
              borderWidth: 1,
            },
          ],
        },
        options: {
          responsive: true,
          interaction: { mode: "index", intersect: false },
          plugins: { legend: { labels: { color: "#e7ecf1", boxWidth: 12, font: { size: 11 } } } },
          scales: {
            x: { ticks: { color: "#8b98a5", maxTicksLimit: 8 }, grid: { color: "rgba(255,255,255,0.06)" } },
            y: { ticks: { color: "#8b98a5" }, grid: { color: "rgba(255,255,255,0.06)" } },
          },
        },
      });
    }

    function renderFactorBChart() {
      const { hist, now, fromStore } = loadFactorBSeries();
      const p30 = percentile(hist, 0.3);
      const p70 = percentile(hist, 0.7);
      const cur = now == null ? hist[hist.length - 1] : now;
      const labels = hist.map((_, i) => `T-${hist.length - i}`);
      labels[labels.length - 1] = "最新";
      const n = hist.length;
      let vote = "中间带弃权";
      if (cur >= p70) vote = "红利票";
      else if (cur <= p30) vote = "成长票";
      document.getElementById("factor-b-note").textContent =
        `当前利差=${cur.toFixed(2)}% · P30=${p30.toFixed(2)} · P70=${p70.toFixed(2)} → ${vote}` +
        (fromStore ? "" : "（当前为示例数据，可在风格助手「手动输入」维护利差）");

      // 用折线展示历史，最新点用单独高亮 dataset 不易，直接全序列
      upsertChart("B", "factor-b-chart", {
        type: "line",
        data: {
          labels,
          datasets: [
            {
              label: "红利-国债利差",
              data: hist,
              borderColor: "#f0b429",
              tension: 0.15,
              pointRadius: 2,
              borderWidth: 2,
            },
            {
              label: "P70 上边界",
              data: lineConst(n, p70),
              borderColor: "#e85d4c",
              borderDash: [6, 4],
              pointRadius: 0,
              borderWidth: 1.5,
            },
            {
              label: "P30 下边界",
              data: lineConst(n, p30),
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
          plugins: { legend: { labels: { color: "#e7ecf1", boxWidth: 12, font: { size: 11 } } } },
          scales: {
            x: { ticks: { color: "#8b98a5", maxTicksLimit: 8 }, grid: { color: "rgba(255,255,255,0.06)" } },
            y: { ticks: { color: "#8b98a5" }, grid: { color: "rgba(255,255,255,0.06)" } },
          },
        },
      });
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

    function mark(text, cls) {
      return `<span class="${cls || "hl"}">${text}</span>`;
    }

    function readDualFromLocal() {
      try {
        const hist = JSON.parse(localStorage.getItem("shibor_history_v1") || "[]");
        const prev = localStorage.getItem("shibor_prev_signal_v1");
        const last = Array.isArray(hist) && hist.length ? hist[0] : null;
        return { last, prev };
      } catch (e) {
        return { last: null, prev: null };
      }
    }

    function dualText(vote) {
      if (vote === "growth") return "偏成长";
      if (vote === "dividend") return "偏红利";
      if (vote == null) return "弃权";
      return "未知";
    }

    /** 综合：点位比值图 + 因子A/B/边界 → 底部结论（核心重点高亮） */
    function renderConclusion(latest, history) {
      const el = document.getElementById("conclusion-text");
      if (!latest || !latest.ok) {
        el.textContent = "最新行情不足，暂无法生成综合结论。";
        return;
      }

      const ratio = latest.ratio;
      const band = latest.band;
      let bandDesc;
      let bandCls = "hl";
      if (ratio > 0.7) {
        bandDesc = "突破上线 0.7，比值偏高区";
        bandCls = "hl-up";
      } else if (ratio < 0.3) {
        bandDesc = "跌破下线 0.3，比值偏低区";
        bandCls = "hl-down";
      } else {
        bandDesc = "处于 0.3～0.7 中性观察带";
        bandCls = "hl";
      }

      let trendDesc = "样本不足，走势暂不确定";
      if (history && history.ok && history.ratios && history.ratios.length >= 2) {
        const first = history.ratios[0];
        const last = history.ratios[history.ratios.length - 1];
        const chg = last - first;
        const n = history.count;
        if (chg > 0.02) trendDesc = `近 ${n} 个交易日累计上行约 ${chg.toFixed(4)}`;
        else if (chg < -0.02) trendDesc = `近 ${n} 个交易日累计下行约 ${Math.abs(chg).toFixed(4)}`;
        else trendDesc = `近 ${n} 个交易日整体震荡，累计变动约 ${chg.toFixed(4)}`;
      }

      const ratioSignal =
        band === "gem" ? "关注创业板机会" :
        band === "div" ? "关注中证红利机会" : "中性区间，建议观望";

      const dual = readDualFromLocal();
      let dualPart;
      if (dual.last) {
        const a = dualText(dual.last.voteA);
        const b = dualText(dual.last.voteB);
        const final = dual.last.signalText || dualText(dual.last.signal);
        const held = dual.last.held ? "（维持上一期，不换手）" : "";
        dualPart =
          `风格轮动上，因子A给出${mark(a, a.includes("成长") ? "hl-down" : a.includes("红利") ? "hl-up" : "hl-gold")}，` +
          `因子B给出${mark(b, b.includes("成长") ? "hl-down" : b.includes("红利") ? "hl-up" : "hl-gold")}，` +
          `按「一致执行 / 打架维持 / 死区沿用」合成后，当前结论为` +
          `${mark(final + held, final.includes("成长") ? "hl-down" : "hl-up")}。`;
      } else {
        dualPart =
          `双因子（SHIBOR + 利差）尚未在本机计算出票，` +
          `请到 ${mark("风格助手", "hl-gold")} 完成一次计算后，本结论会自动并入因子A/B合成结果。`;
      }

      el.innerHTML =
        `综合来看：点位比值当前为 ${mark(ratio.toFixed(4))}，${mark(bandDesc, bandCls)}；` +
        `历史轨迹显示${mark(trendDesc)}。` +
        `固定阈值视角下策略信号为${mark(ratioSignal, band === "neutral" ? "hl" : band === "gem" ? "hl-down" : "hl-up")}。` +
        dualPart +
        `执行纪律上请牢记：${mark("每月只看一次", "hl-gold")}、` +
        `${mark("信号不变就不动仓", "hl-gold")}；` +
        `比值 0.3/0.7 仅作观察带，风格仓位以双因子合成为准。`;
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
        const histOk = history.ok ? history : (history1.ok ? history1 : null);
        if (!history.ok) errors.push(history.error || "历史数据失败");
        if (histOk) {
          renderChart(histOk.dates, histOk.ratios);
          renderRange(histOk);
          if (history.warning) notes.push(history.warning);
        }
        renderFactorAChart();
        renderFactorBChart();
        renderConclusion(latest.ok ? latest : null, histOk);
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
