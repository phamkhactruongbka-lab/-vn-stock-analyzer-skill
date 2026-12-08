"""Lightweight local web UI for the vn-stock-analyzer skill (Python stdlib HTTP server)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from technical_indicators import analyze_bars, assess_market_posture, evaluate_trade_gate
from vndirect_client import VNDirectClient, VNDirectError

HTML_PAGE = """<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Vietnam Stock Analyzer — Claude Trading Skills</title>
  <style>
    :root {
      --bg: #0f172a;
      --panel: #1e293b;
      --border: #334155;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --green: #22c55e;
      --red: #ef4444;
      --amber: #f59e0b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    .container { max-width: 1240px; margin: 0 auto; padding: 24px 16px 48px; }
    h1 { margin: 0 0 6px; font-size: 1.6rem; }
    .subtitle { color: var(--muted); margin: 0 0 18px; font-size: 0.95rem; }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      margin-bottom: 16px;
    }
    .posture-bar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      border-left: 4px solid var(--accent);
    }
    .posture-bar.OFFENSIVE, .posture-bar.CONSTRUCTIVE { border-left-color: var(--green); }
    .posture-bar.SELECTIVE, .posture-bar.CAUTIOUS { border-left-color: var(--amber); }
    .posture-bar.DEFENSIVE { border-left-color: var(--red); }
    .controls {
      display: grid;
      grid-template-columns: 2fr 1fr 1fr auto;
      gap: 12px;
      align-items: end;
    }
    @media (max-width: 820px) {
      .controls { grid-template-columns: 1fr; }
    }
    label { display: block; font-size: 0.8rem; color: var(--muted); margin-bottom: 4px; }
    input, select, button {
      width: 100%;
      padding: 9px 12px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: #0b1220;
      color: var(--text);
      font-size: 0.92rem;
    }
    button {
      background: var(--accent);
      color: #082f49;
      font-weight: 700;
      border: none;
      cursor: pointer;
      padding: 10px 18px;
    }
    button:disabled { opacity: 0.6; cursor: wait; }
    .presets { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; align-items: center; }
    .preset-btn {
      width: auto;
      background: #0b1220;
      color: var(--text);
      border: 1px solid var(--border);
      font-weight: 500;
      font-size: 0.82rem;
      padding: 5px 10px;
    }
    .preset-btn:hover { border-color: var(--accent); }
    .toggle-label {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      margin: 0 0 0 auto;
      font-size: 0.85rem;
      color: var(--text);
      cursor: pointer;
    }
    .toggle-label input { width: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
    th, td {
      padding: 9px 8px;
      border-bottom: 1px solid var(--border);
      text-align: right;
      white-space: nowrap;
    }
    th:first-child, td:first-child, th:nth-child(2), td:nth-child(2), th:last-child, td:last-child {
      text-align: left;
    }
    th { color: var(--muted); font-weight: 600; font-size: 0.78rem; }
    tr.clickable { cursor: pointer; }
    tr.clickable:hover { background: rgba(56, 189, 248, 0.08); }
    tr.selected-row { background: rgba(56, 189, 248, 0.14); }
    .pos { color: var(--green); }
    .neg { color: var(--red); }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 600;
      background: #334155;
    }
    .badge.STRONG_UPTREND, .badge.UPTREND, .badge.APPROVED { background: rgba(34, 197, 94, 0.2); color: #86efac; }
    .badge.RECOVERY, .badge.CAUTION { background: rgba(245, 158, 11, 0.2); color: #fcd34d; }
    .badge.DOWNTREND, .badge.REJECTED { background: rgba(239, 68, 68, 0.2); color: #fca5a5; }
    .grid-2 { display: grid; grid-template-columns: 1.35fr 1fr; gap: 16px; }
    @media (max-width: 920px) { .grid-2 { grid-template-columns: 1fr; } }
    .status { font-size: 0.86rem; color: var(--muted); margin-top: 8px; }
    .error { color: #fca5a5; }
    svg { width: 100%; height: 240px; display: block; }
    .kv { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 12px; font-size: 0.86rem; margin-bottom: 12px; }
    .kv div { display: flex; justify-content: space-between; border-bottom: 1px dashed var(--border); padding: 4px 0; }
    .kv span:first-child { color: var(--muted); }
    .gate-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
    .gate-box {
      margin-top: 12px;
      padding: 10px 12px;
      border-radius: 8px;
      background: #0b1220;
      border: 1px solid var(--border);
      font-size: 0.88rem;
    }
    .gate-box ul { margin: 6px 0 0; padding-left: 18px; color: var(--muted); }
  </style>
</head>
<body>
  <div class="container">
    <h1>Vietnam Stock Analyzer</h1>
    <p class="subtitle">Lọc pha thị trường, quét VCP/sức mạnh giá &amp; kiểm duyệt rủi ro trước lệnh (HOSE / HNX / UPCOM)</p>

    <div class="card posture-bar" id="postureCard" style="display:none;"></div>

    <div class="card">
      <div class="controls">
        <div>
          <label for="tickers">Mã cổ phiếu / chỉ số (cách nhau bởi dấu phẩy hoặc khoảng trắng)</label>
          <input id="tickers" value="FPT, VCB, HPG, MWG, SSI, TCB, MBB" />
        </div>
        <div>
          <label for="days">Số ngày lịch sử</label>
          <select id="days">
            <option value="180">180 ngày (~6 tháng)</option>
            <option value="400" selected>400 ngày (~1.5 năm)</option>
            <option value="730">730 ngày (~2 năm)</option>
          </select>
        </div>
        <div>
          <label for="benchmark">Chỉ số so sánh (RS &amp; Exposure)</label>
          <select id="benchmark">
            <option value="VNINDEX" selected>VNINDEX</option>
            <option value="VN30">VN30</option>
            <option value="HNX">HNX</option>
            <option value="">Không so sánh</option>
          </select>
        </div>
        <div>
          <button id="runBtn" onclick="runAnalysis()">Phân tích</button>
        </div>
      </div>
      <div class="presets">
        <button class="preset-btn" onclick="setTickers('FPT, VCB, HPG, MWG, SSI, TCB, MBB')">Bluechips</button>
        <button class="preset-btn" onclick="setTickers('VCB, BID, CTG, TCB, MBB, ACB, STB, VPB')">Ngân hàng</button>
        <button class="preset-btn" onclick="setTickers('SSI, VND, HCM, VCI, FTS, MBS')">Chứng khoán</button>
        <button class="preset-btn" onclick="setTickers('HPG, HSG, NKG')">Thép</button>
        <button class="preset-btn" onclick="setTickers('FPT, CTR, CMG, MWG, PNJ, DGW')">Công nghệ &amp; Bán lẻ</button>
        <button class="preset-btn" onclick="setTickers('VNINDEX, VN30, HNX, UPCOM')">Chỉ số thị trường</button>
        <label class="toggle-label">
          <input type="checkbox" id="filterTop" onchange="renderTable(currentData)" />
          Chỉ hiện Top Setup (Trend ≥ 5 &amp; VCP ≥ 2)
        </label>
      </div>
      <div id="status" class="status"></div>
    </div>

    <div class="card" style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>Mã</th>
            <th>Sàn</th>
            <th>Ngày</th>
            <th>Giá (nghìn)</th>
            <th>1D %</th>
            <th>RSI(14)</th>
            <th>ATR%</th>
            <th>Vol Ratio</th>
            <th>3M %</th>
            <th>RS vs Bench</th>
            <th>VCP</th>
            <th>Trend</th>
            <th>Trạng thái</th>
          </tr>
        </thead>
        <tbody id="resultsBody">
          <tr><td colspan="13" style="text-align:center;color:var(--muted);">Đang tải dữ liệu...</td></tr>
        </tbody>
      </table>
    </div>

    <div class="grid-2" id="detailPanel" style="display:none;">
      <div class="card">
        <h3 id="chartTitle" style="margin-top:0;">Biểu đồ giá đóng cửa</h3>
        <svg id="priceChart" viewBox="0 0 640 240" preserveAspectRatio="none"></svg>
        <div class="kv" id="detailKv" style="margin-top:12px;"></div>
      </div>
      <div class="card">
        <h3 style="margin-top:0;">Kiểm duyệt rủi ro trước lệnh (Risk Gatekeeper)</h3>
        <div class="gate-grid">
          <div>
            <label>Giá vào (nghìn)</label>
            <input id="entryPrice" type="number" step="0.1" oninput="runGate()" />
          </div>
          <div>
            <label>Cắt lỗ (nghìn)</label>
            <input id="stopPrice" type="number" step="0.1" oninput="runGate()" />
          </div>
          <div>
            <label>Mục tiêu (nghìn)</label>
            <input id="targetPrice" type="number" step="0.1" oninput="runGate()" />
          </div>
          <div>
            <label>Vốn (triệu VND)</label>
            <input id="capitalM" type="number" value="100" oninput="runGate()" />
          </div>
          <div>
            <label>Rủi ro (% NAV)</label>
            <input id="riskPct" type="number" step="0.1" value="1.0" oninput="runGate()" />
          </div>
          <div>
            <label>Trần tỷ trọng (%)</label>
            <input id="maxPosPct" type="number" step="1" value="20" oninput="runGate()" />
          </div>
        </div>
        <div id="gateResult" class="gate-box">Đang tính toán...</div>
      </div>
    </div>
  </div>

  <script>
    let currentData = null;
    let selectedTicker = null;

    function setTickers(val) {
      document.getElementById('tickers').value = val;
      runAnalysis();
    }

    function fmt(v, suffix = '') {
      return v === null || v === undefined ? '-' : `${v}${suffix}`;
    }

    async function runAnalysis() {
      const btn = document.getElementById('runBtn');
      const status = document.getElementById('status');
      const tickers = document.getElementById('tickers').value.trim();
      const days = document.getElementById('days').value;
      const benchmark = document.getElementById('benchmark').value;
      if (!tickers) return;

      btn.disabled = true;
      status.className = 'status';
      status.textContent = 'Đang tải dữ liệu từ VNDIRECT...';

      try {
        const params = new URLSearchParams({ tickers, days, benchmark });
        const resp = await fetch(`/api/analyze?${params.toString()}`);
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || 'Lỗi API');

        currentData = data;
        renderPosture(data.market_posture);
        renderTable(data);
        status.textContent = `Cập nhật lúc ${data.generated_at} • Nguồn: ${data.source}` +
          (data.errors?.length ? ` • Lỗi: ${data.errors.map(e => `${e.ticker}: ${e.error}`).join('; ')}` : '');
      } catch (err) {
        status.className = 'status error';
        status.textContent = `Lỗi: ${err.message}`;
      } finally {
        btn.disabled = false;
      }
    }

    function renderPosture(posture) {
      const card = document.getElementById('postureCard');
      if (!posture) {
        card.style.display = 'none';
        return;
      }
      card.style.display = 'flex';
      card.className = `card posture-bar ${posture.posture}`;
      const benchText = posture.benchmark
        ? `${posture.benchmark}: ${posture.close} (${fmt(posture.pct_change_1d, '%')}) • Trend ${posture.trend_score}/${posture.trend_max}`
        : 'Không dùng benchmark';
      card.innerHTML = `
        <div>
          <div style="font-size:0.82rem;color:var(--muted);">Bối cảnh thị trường (${benchText})</div>
          <div style="font-weight:600;margin-top:2px;">${posture.guidance}</div>
        </div>
        <div style="text-align:right;">
          <span class="badge ${posture.regime}">${posture.regime}</span>
          <div style="font-size:0.86rem;margin-top:4px;">Tỷ trọng tối đa khuyến nghị: <strong>${posture.max_exposure_pct}%</strong></div>
        </div>
      `;
    }

    function renderTable(data) {
      const tbody = document.getElementById('resultsBody');
      const onlyTop = document.getElementById('filterTop').checked;
      const allResults = data?.results || [];
      const rows = onlyTop
        ? allResults.filter(x => (x.trend_score >= 5 && x.vcp_score >= 2))
        : allResults;

      if (rows.length === 0) {
        tbody.innerHTML = '<tr><td colspan="13" style="text-align:center;color:var(--muted);">Không có mã nào đạt bộ lọc hiện tại</td></tr>';
        document.getElementById('detailPanel').style.display = 'none';
        return;
      }
      tbody.innerHTML = rows.map(item => {
        const d1Class = item.pct_change_1d > 0 ? 'pos' : (item.pct_change_1d < 0 ? 'neg' : '');
        const r3Class = item.return_3m_pct > 0 ? 'pos' : (item.return_3m_pct < 0 ? 'neg' : '');
        const rsVal = item.rs_3m_vs_benchmark_pct;
        const rsText = rsVal === null || rsVal === undefined ? '-' : `${rsVal > 0 ? '+' : ''}${rsVal}%`;
        const isSel = selectedTicker === item.ticker ? 'selected-row' : '';
        return `
          <tr class="clickable ${isSel}" onclick="selectTicker('${item.ticker}')">
            <td><strong>${item.ticker}</strong></td>
            <td>${item.floor || '-'}</td>
            <td>${item.latest_date}</td>
            <td><strong>${item.close}</strong></td>
            <td class="${d1Class}">${fmt(item.pct_change_1d, '%')}</td>
            <td>${fmt(item.rsi14)}</td>
            <td>${fmt(item.atr_pct, '%')}</td>
            <td>${fmt(item.volume_ratio, 'x')}</td>
            <td class="${r3Class}">${fmt(item.return_3m_pct, '%')}</td>
            <td>${rsText}</td>
            <td>${item.vcp_score}/${item.vcp_max}</td>
            <td>${item.trend_score}/${item.trend_max}</td>
            <td><span class="badge ${item.regime}">${item.regime}</span></td>
          </tr>
        `;
      }).join('');

      const active = rows.find(x => x.ticker === selectedTicker) || rows[0];
      selectTicker(active.ticker, false);
    }

    function selectTicker(ticker, rerenderHighlight = true) {
      const item = currentData?.results?.find(x => x.ticker === ticker);
      if (!item) return;
      selectedTicker = ticker;
      if (rerenderHighlight) {
        document.querySelectorAll('#resultsBody tr').forEach(tr => {
          tr.classList.toggle('selected-row', tr.firstElementChild?.textContent === ticker);
        });
      }

      document.getElementById('detailPanel').style.display = 'grid';
      document.getElementById('chartTitle').textContent = `${item.ticker} — Giá đóng cửa (${item.series.length} phiên)`;

      const riskDist = item.atr14 ? Math.max(0.5, 2 * item.atr14) : item.close * 0.07;
      const defaultStop = Math.max(0.1, item.close - riskDist).toFixed(2);
      const defaultTarget = (item.close + 2.5 * riskDist).toFixed(2);

      document.getElementById('entryPrice').value = item.close;
      document.getElementById('stopPrice').value = defaultStop;
      document.getElementById('targetPrice').value = defaultTarget;

      document.getElementById('detailKv').innerHTML = `
        <div><span>SMA 20 / 50</span><span>${fmt(item.sma20)} / ${fmt(item.sma50)}</span></div>
        <div><span>SMA 150 / 200</span><span>${fmt(item.sma150)} / ${fmt(item.sma200)}</span></div>
        <div><span>Đỉnh / Đáy 52W</span><span>${fmt(item.high_52w)} / ${fmt(item.low_52w)}</span></div>
        <div><span>Cách đỉnh 52W</span><span>${fmt(item.pct_from_52w_high, '%')}</span></div>
        <div><span>VCP / Thu hẹp biên</span><span>${item.vcp_score}/${item.vcp_max} (${fmt(item.range_contraction_ratio, 'x')})</span></div>
        <div><span>Cạn cung (Vol 5/50)</span><span>${fmt(item.volume_dry_up_ratio, 'x')}</span></div>
      `;
      drawChart(item.series);
      runGate();
    }

    function drawChart(series) {
      const svg = document.getElementById('priceChart');
      if (!series || series.length < 2) {
        svg.innerHTML = '';
        return;
      }
      const w = 640, h = 240, pad = 14;
      const vals = series.map(p => p.close);
      const min = Math.min(...vals), max = Math.max(...vals);
      const span = max - min || 1;
      const pts = vals.map((v, i) => {
        const x = pad + (i / (vals.length - 1)) * (w - 2 * pad);
        const y = h - pad - ((v - min) / span) * (h - 2 * pad);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      }).join(' ');
      const last = vals[vals.length - 1];
      const first = vals[0];
      const color = last >= first ? '#22c55e' : '#ef4444';
      svg.innerHTML = `
        <polyline fill="none" stroke="${color}" stroke-width="2.2" points="${pts}" />
        <text x="${pad}" y="18" fill="#94a3b8" font-size="11">Min: ${min.toFixed(2)} | Max: ${max.toFixed(2)} | Latest: ${last.toFixed(2)}</text>
      `;
    }

    async function runGate() {
      const item = currentData?.results?.find(x => x.ticker === selectedTicker);
      if (!item) return;
      const box = document.getElementById('gateResult');
      const payload = {
        stock: item,
        market_posture: currentData.market_posture,
        entry: parseFloat(document.getElementById('entryPrice').value || '0'),
        stop: parseFloat(document.getElementById('stopPrice').value || '0'),
        target: parseFloat(document.getElementById('targetPrice').value || '0'),
        capital_million_vnd: parseFloat(document.getElementById('capitalM').value || '0'),
        risk_pct: parseFloat(document.getElementById('riskPct').value || '0'),
        max_position_pct: parseFloat(document.getElementById('maxPosPct').value || '20'),
      };
      try {
        const resp = await fetch('/api/gate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const g = await resp.json();
        const reasonsHtml = g.reasons?.length
          ? `<ul>${g.reasons.map(r => `<li>${r}</li>`).join('')}</ul>`
          : '<div style="color:#86efac;margin-top:6px;">Đạt toàn bộ tiêu chí quản trị rủi ro.</div>';
        box.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span>Kết quả duyệt lệnh: <span class="badge ${g.verdict}">${g.verdict}</span></span>
            <span>R:R = <strong>${g.rr_ratio ?? '-'}</strong></span>
          </div>
          <div style="margin-top:8px;">
            Khối lượng: <strong>${g.lot_shares.toLocaleString()} cp</strong> (${g.lots ?? 0} lô) •
            Giá trị: <strong>${g.position_value_m} tr</strong> (${g.position_pct}% NAV) •
            Rủi ro thực: <strong>${g.actual_risk_m} tr</strong> (${g.actual_risk_pct}%)
          </div>
          ${reasonsHtml}
        `;
      } catch (err) {
        box.textContent = `Lỗi kiểm duyệt: ${err.message}`;
      }
    }

    runAnalysis();
  </script>
</body>
</html>
"""


def _parse_tickers(raw: str) -> list[str]:
    tokens = raw.replace(",", " ").split()
    seen: set[str] = set()
    result: list[str] = []
    for tok in tokens:
        code = tok.strip().upper()
        if code and code not in seen:
            seen.add(code)
            result.append(code)
    return result


def analyze_payload(tickers: list[str], days: int, benchmark: str | None) -> dict[str, Any]:
    """Fetch VNDIRECT OHLCV and build JSON payload for the web UI."""
    client = VNDirectClient()
    errors: list[dict[str, str]] = []
    benchmark_bars = None
    benchmark_analysis = None
    bench_code = benchmark.strip().upper() if benchmark else None
    if bench_code:
        try:
            benchmark_bars = client.fetch_ohlcv(bench_code, days=days)
            benchmark_analysis = analyze_bars(bench_code, benchmark_bars)
        except VNDirectError as exc:
            errors.append({"ticker": bench_code, "error": str(exc)})
            bench_code = None

    market_posture = assess_market_posture(benchmark_analysis)

    results: list[dict[str, Any]] = []
    for ticker in tickers:
        try:
            bars = client.fetch_ohlcv(ticker, days=days)
            summary = analyze_bars(ticker, bars, benchmark_bars=benchmark_bars)
            summary["series"] = [{"date": b["date"], "close": b["close"]} for b in bars[-120:]]
            results.append(summary)
        except VNDirectError as exc:
            errors.append({"ticker": ticker, "error": str(exc)})

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": "VNDIRECT finfo-api v4",
        "benchmark": bench_code,
        "market_posture": market_posture,
        "results": results,
        "errors": errors,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = HTML_PAGE.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/analyze":
            qs = parse_qs(parsed.query)
            tickers = _parse_tickers(qs.get("tickers", ["FPT,VCB,HPG"])[0])
            if not tickers:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Vui lòng nhập ít nhất 1 mã cổ phiếu"})
                return
            try:
                days = max(60, min(1500, int(qs.get("days", ["400"])[0])))
            except ValueError:
                days = 400
            benchmark = qs.get("benchmark", ["VNINDEX"])[0].strip() or None
            payload = analyze_payload(tickers, days=days, benchmark=benchmark)
            self._send_json(HTTPStatus.OK, payload)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/gate":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length)
            body = json.loads(raw_body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body"})
            return

        result = evaluate_trade_gate(
            body.get("stock") or {},
            entry=float(body.get("entry") or 0),
            stop=float(body.get("stop") or 0),
            target=float(body["target"]) if body.get("target") else None,
            capital_million_vnd=float(body.get("capital_million_vnd") or 0),
            risk_pct=float(body.get("risk_pct") or 1.0),
            max_position_pct=float(body.get("max_position_pct") or 20.0),
            market_posture=body.get("market_posture"),
        )
        self._send_json(HTTPStatus.OK, result)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run local web UI for Vietnam Stock Analyzer.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Vietnam Stock Analyzer running at http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
