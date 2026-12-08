"""Unit tests for vn-stock-analyzer skill."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
VOL_SIZER_SCRIPTS = REPO_ROOT / "skills" / "volatility-target-sizer" / "scripts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(VOL_SIZER_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(VOL_SIZER_SCRIPTS))

from csv_input import read_single_csv
from technical_indicators import (
    analyze_bars,
    assess_market_posture,
    atr,
    compute_vcp_metrics,
    evaluate_trade_gate,
    rsi,
    sma,
)
from vn_stock_analyzer import export_ohlcv_csv, main
from vndirect_client import VNDirectClient, VNDirectError, normalize_bar


def _make_bars(count: int = 260, start_price: float = 50.0, step: float = 0.15) -> list[dict]:
    from datetime import date, timedelta

    bars = []
    d = date(2025, 1, 2)
    for i in range(count):
        close = round(start_price + i * step, 2)
        bars.append(
            {
                "date": (d + timedelta(days=i)).isoformat(),
                "open": round(close - 0.3, 2),
                "high": round(close + 0.5, 2),
                "low": round(close - 0.6, 2),
                "close": close,
                "volume": 1_000_000 + i * 1000,
                "floor": "HOSE",
                "pct_change": 0.5,
            }
        )
    return bars


def test_normalize_bar_stock_adjusted_and_vnd_multiplier() -> None:
    raw = {
        "date": "2026-12-08",
        "open": 50.0,
        "high": 51.0,
        "low": 49.5,
        "close": 50.5,
        "adOpen": 47.0,
        "adHigh": 48.0,
        "adLow": 46.5,
        "adClose": 47.5,
        "nmVolume": 1234567.0,
        "floor": "HOSE",
        "pctChange": 1.25,
    }
    bar = normalize_bar(raw, is_index=False, adjusted=True, price_multiplier=1000.0)
    assert bar is not None
    assert bar["close"] == 47500.0
    assert bar["open"] == 47000.0
    assert bar["volume"] == 1234567
    assert bar["floor"] == "HOSE"


def test_normalize_bar_rejects_invalid_close() -> None:
    assert normalize_bar({"date": "2026-12-08", "close": 0}) is None
    assert normalize_bar({"date": "2026-12-08", "close": None}) is None
    assert normalize_bar({"date": "bad", "close": 10.0}) is None


def test_vndirect_client_sorts_and_deduplicates() -> None:
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "data": [
            {"date": "2026-12-08", "open": 47.3, "high": 49.3, "low": 47.2, "close": 47.8, "nmVolume": 200},
            {"date": "2026-12-07", "open": 46.0, "high": 47.5, "low": 45.8, "close": 47.2, "nmVolume": 100},
            {"date": "2026-12-07", "open": 46.1, "high": 47.5, "low": 45.8, "close": 47.25, "nmVolume": 150},
        ]
    }
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    client = VNDirectClient(session=mock_session)
    bars = client.fetch_ohlcv("fpt", days=10)
    assert [b["date"] for b in bars] == ["2026-12-07", "2026-12-08"]
    assert bars[0]["close"] == 47.25


def test_vndirect_client_http_error_raises() -> None:
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    client = VNDirectClient(session=mock_session)
    with pytest.raises(VNDirectError, match="HTTP 500"):
        client.fetch_ohlcv("FPT")


def test_technical_indicators_and_analyze_bars() -> None:
    bars = _make_bars(260, start_price=40.0, step=0.2)
    bench = _make_bars(260, start_price=1200.0, step=0.5)

    assert sma([1.0, 2.0, 3.0], 2) == pytest.approx(2.5)
    assert rsi([b["close"] for b in bars], 14) == pytest.approx(100.0)
    assert atr(bars, 14) is not None

    summary = analyze_bars("FPT", bars, benchmark_bars=bench)
    assert summary["ticker"] == "FPT"
    assert summary["regime"] == "STRONG_UPTREND"
    assert summary["trend_score"] == 8
    assert summary["rs_3m_vs_benchmark_pct"] is not None


def test_export_ohlcv_csv_compatible_with_volatility_target_sizer(tmp_path: Path) -> None:
    bars = _make_bars(30)
    csv_path = tmp_path / "FPT_ohlcv.csv"
    export_ohlcv_csv(bars, str(csv_path))

    dates, closes, prov = read_single_csv(str(csv_path), "date", "close")
    assert len(dates) == 30
    assert closes[-1] == bars[-1]["close"]
    assert prov["rows"] == 30


def test_cli_main_generates_reports_and_csv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sample_bars = _make_bars(60)
    monkeypatch.setattr(
        VNDirectClient,
        "fetch_ohlcv",
        lambda self, ticker, **kwargs: sample_bars,
    )

    rc = main(
        [
            "--tickers",
            "FPT",
            "--no-benchmark",
            "--export-csv",
            "--output-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0
    json_files = list(tmp_path.glob("vn_stock_analyzer_*.json"))
    md_files = list(tmp_path.glob("vn_stock_analyzer_*.md"))
    csv_files = list(tmp_path.glob("FPT_ohlcv_*.csv"))
    assert len(json_files) == 1
    assert len(md_files) == 1
    assert len(csv_files) == 1

    payload = json.loads(json_files[0].read_text(encoding="utf-8"))
    assert payload["results"][0]["ticker"] == "FPT"


def test_vcp_metrics_and_market_posture() -> None:
    bars = _make_bars(260, start_price=40.0, step=0.2)
    vcp = compute_vcp_metrics(bars)
    assert vcp["vcp_max"] == 4
    assert 0 <= vcp["vcp_score"] <= 4

    bench_summary = analyze_bars("VNINDEX", bars)
    posture = assess_market_posture(bench_summary)
    assert posture["regime"] == "STRONG_UPTREND"
    assert posture["max_exposure_pct"] == 100


def test_evaluate_trade_gate_approved_and_rejected() -> None:
    stock_ok = {"ticker": "FPT", "rsi14": 58.0, "regime": "STRONG_UPTREND"}
    posture_ok = {"regime": "UPTREND"}

    approved = evaluate_trade_gate(
        stock_ok,
        entry=50.0,
        stop=46.0,
        target=60.0,
        capital_million_vnd=200.0,
        risk_pct=1.0,
        max_position_pct=20.0,
        market_posture=posture_ok,
    )
    assert approved["verdict"] == "APPROVED"
    assert approved["lot_shares"] == 500
    assert approved["rr_ratio"] == 2.5

    rejected_rr = evaluate_trade_gate(
        stock_ok,
        entry=50.0,
        stop=45.0,
        target=54.0,
        capital_million_vnd=200.0,
        risk_pct=1.0,
        market_posture=posture_ok,
    )
    assert rejected_rr["verdict"] == "REJECTED"
    assert any("Reward/Risk" in r for r in rejected_rr["reasons"])

    caution_downtrend = evaluate_trade_gate(
        {"ticker": "VCB", "rsi14": 30.0, "regime": "DOWNTREND"},
        entry=50.0,
        stop=46.0,
        target=60.0,
        capital_million_vnd=200.0,
        risk_pct=1.0,
        market_posture={"regime": "DOWNTREND"},
    )
    assert caution_downtrend["verdict"] == "CAUTION"

