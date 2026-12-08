---
layout: default
title: "Vn Stock Analyzer"
grand_parent: English
parent: Skill Guides
nav_order: 76
lang_peer: /ja/skills/vn-stock-analyzer/
permalink: /en/skills/vn-stock-analyzer/
generated: true
---

# Vn Stock Analyzer
{: .no_toc }

Fetch and analyze Vietnamese stock market (HOSE, HNX, UPCOM) OHLCV data and indices (VNINDEX, VN30, HNX, UPCOM) using public VNDIRECT APIs. Calculates technical indicators (SMA, EMA, RSI, ATR, volume ratio, 52-week range, trend template, relative strength vs VNINDEX), generates Markdown/JSON reports, and exports standardized CSVs compatible with other skills.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/vn-stock-analyzer){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

Fetch historical daily OHLCV data for Vietnamese equities, ETFs, and market indices without requiring paid API keys, compute technical and trend metrics, and export standardized CSV/JSON/Markdown outputs.

---

## 2. When to Use

- User asks to analyze Vietnamese stocks (e.g., `FPT`, `VCB`, `HPG`, `MWG`, `SSI`) or indices (`VNINDEX`, `VN30`, `HNX`, `UPCOM`).
- User wants technical indicators, trend checks, or relative strength vs `VNINDEX` for Vietnam equities.
- User wants to export Vietnamese stock OHLCV CSV files for downstream skills such as `volatility-target-sizer` or `backtest-expert`.

---

## 3. Prerequisites

- No API keys required (uses public VNDIRECT `finfo-api` endpoints).
- Python 3.11+ with `requests` (included in repository dependencies).
- Network access to `api-finfo.vndirect.com.vn`.

---

## 4. Quick Start

```bash
python skills/vn-stock-analyzer/scripts/vn_stock_analyzer.py \
  --tickers FPT VCB HPG \
  --days 400 \
  --export-csv \
  --output-dir reports/
```

---

## 5. Workflow

### Step 1: Run the Analyzer Script

Analyze one or more Vietnamese tickers (with `VNINDEX` benchmark comparison and CSV export):

```bash
python skills/vn-stock-analyzer/scripts/vn_stock_analyzer.py \
  --tickers FPT VCB HPG \
  --days 400 \
  --export-csv \
  --output-dir reports/
```

To output stock prices in full VND (instead of thousand-VND):

```bash
python skills/vn-stock-analyzer/scripts/vn_stock_analyzer.py \
  --tickers FPT \
  --vnd \
  --export-csv \
  --output-dir reports/
```

### Step 2: Review Outputs

- **Markdown report**: `reports/vn_stock_analyzer_<timestamp>.md`
- **JSON report**: `reports/vn_stock_analyzer_<timestamp>.json`
- **Optional OHLCV CSV** (when `--export-csv` is set): `reports/<TICKER>_ohlcv_<date>.csv` with ascending ISO dates (`date,open,high,low,close,volume`), directly compatible with `volatility-target-sizer`.

### Step 3: Chain with Downstream Skills (Optional)

- Pass the exported CSV to `volatility-target-sizer` for volatility-targeted position sizing.
- Pass entry price, stop-loss, and ATR from the report to `position-sizer` for risk-based share sizing (remembering HOSE/HNX/UPCOM 100-share lot sizes).

---

## 6. Resources

**Scripts:**

- `skills/vn-stock-analyzer/scripts/technical_indicators.py`
- `skills/vn-stock-analyzer/scripts/vn_stock_analyzer.py`
- `skills/vn-stock-analyzer/scripts/vndirect_client.py`
