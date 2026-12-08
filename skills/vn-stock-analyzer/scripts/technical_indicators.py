"""Pure-Python technical indicators and trend checks for OHLCV bars."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def sma(values: Sequence[float], period: int) -> float | None:
    """Return Simple Moving Average of the last ``period`` values."""
    if period <= 0 or len(values) < period:
        return None
    return sum(values[-period:]) / period


def ema_series(values: Sequence[float], period: int) -> list[float]:
    """Return Exponential Moving Average series."""
    if period <= 0 or len(values) < period:
        return []
    k = 2.0 / (period + 1)
    result = [sum(values[:period]) / period]
    for price in values[period:]:
        result.append(price * k + result[-1] * (1.0 - k))
    return result


def rsi(closes: Sequence[float], period: int = 14) -> float | None:
    """Return Wilder RSI(period) for the latest bar."""
    if period <= 0 or len(closes) < period + 1:
        return None
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(d, 0.0) for d in deltas]
    losses = [max(-d, 0.0) for d in deltas]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def atr(bars: Sequence[dict[str, Any]], period: int = 14) -> float | None:
    """Return Wilder ATR(period) for chronological OHLCV bars."""
    if period <= 0 or len(bars) < period + 1:
        return None
    trs: list[float] = []
    for i in range(1, len(bars)):
        high = float(bars[i]["high"])
        low = float(bars[i]["low"])
        prev_close = float(bars[i - 1]["close"])
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        trs.append(tr)

    val = sum(trs[:period]) / period
    for tr in trs[period:]:
        val = (val * (period - 1) + tr) / period
    return val


def pct_return(closes: Sequence[float], lookback: int) -> float | None:
    """Return percentage return over ``lookback`` bars."""
    if lookback <= 0 or len(closes) <= lookback:
        return None
    base = closes[-1 - lookback]
    if base <= 0:
        return None
    return ((closes[-1] / base) - 1.0) * 100.0


def compute_vcp_metrics(bars: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Compute Volatility Contraction Pattern (VCP) tightness and volume dry-up metrics."""
    if len(bars) < 50:
        return {
            "vcp_score": 0,
            "vcp_max": 4,
            "range_contraction_ratio": None,
            "volume_dry_up_ratio": None,
            "tight_10d_pct": None,
        }

    ranges_pct = []
    for bar in bars[-50:]:
        close_p = float(bar["close"])
        if close_p > 0:
            ranges_pct.append((float(bar["high"]) - float(bar["low"])) / close_p * 100.0)
        else:
            ranges_pct.append(0.0)

    avg_range_50 = sum(ranges_pct) / len(ranges_pct)
    avg_range_10 = sum(ranges_pct[-10:]) / 10.0
    contraction_ratio = (avg_range_10 / avg_range_50) if avg_range_50 > 0 else None

    recent_closes = [float(b["close"]) for b in bars[-10:]]
    tight_10d_pct = (
        (max(recent_closes) - min(recent_closes)) / min(recent_closes) * 100.0
        if min(recent_closes) > 0
        else None
    )

    vols = [float(b["volume"]) for b in bars[-50:]]
    avg_vol_50 = sum(vols) / len(vols)
    avg_vol_5 = sum(vols[-5:]) / 5.0
    vol_dry_up = (avg_vol_5 / avg_vol_50) if avg_vol_50 > 0 else None

    score = 0
    if contraction_ratio is not None and contraction_ratio < 0.85:
        score += 1
    if tight_10d_pct is not None and tight_10d_pct <= 8.0:
        score += 1
    if vol_dry_up is not None and vol_dry_up < 0.85:
        score += 1
    if len(bars) >= 20 and float(bars[-1]["close"]) >= max(float(b["close"]) for b in bars[-20:]) * 0.95:
        score += 1

    return {
        "vcp_score": score,
        "vcp_max": 4,
        "range_contraction_ratio": round(contraction_ratio, 2) if contraction_ratio is not None else None,
        "volume_dry_up_ratio": round(vol_dry_up, 2) if vol_dry_up is not None else None,
        "tight_10d_pct": round(tight_10d_pct, 2) if tight_10d_pct is not None else None,
    }


def assess_market_posture(benchmark_analysis: dict[str, Any] | None) -> dict[str, Any]:
    """Translate benchmark regime into an exposure posture for risk control."""
    if not benchmark_analysis:
        return {
            "benchmark": None,
            "regime": "UNKNOWN",
            "max_exposure_pct": 50,
            "posture": "NEUTRAL",
            "guidance": "Không có benchmark — duy trì tỷ trọng trung bình (tối đa 50%) và chọn lọc kỹ.",
        }

    regime = benchmark_analysis.get("regime", "CONSOLIDATION")
    mapping = {
        "STRONG_UPTREND": (100, "OFFENSIVE", "Thị trường tăng mạnh — có thể giải ngân tối đa 80-100% vào cổ phiếu dẫn dắt."),
        "UPTREND": (80, "CONSTRUCTIVE", "Thị trường xu hướng tăng — ưu tiên cổ phiếu có Trend >= 6/8 và RS dương (tối đa 80%)."),
        "RECOVERY": (50, "SELECTIVE", "Thị trường đang hồi phục — chỉ giải ngân thăm dò tối đa 30-50%, ưu tiên mã giữ nền tốt."),
        "CONSOLIDATION": (40, "CAUTIOUS", "Thị trường đi ngang — giữ tỷ trọng tối đa 40%, tránh mua đuổi."),
        "DOWNTREND": (20, "DEFENSIVE", "Thị trường xu hướng giảm — ưu tiên phòng thủ (tối đa 0-20%), hạn chế mở vị thế mua mới."),
    }
    max_exp, posture, guidance = mapping.get(
        regime,
        (50, "NEUTRAL", "Theo dõi chặt chẽ và quản trị rủi ro trên từng lệnh."),
    )
    return {
        "benchmark": benchmark_analysis.get("ticker"),
        "latest_date": benchmark_analysis.get("latest_date"),
        "close": benchmark_analysis.get("close"),
        "pct_change_1d": benchmark_analysis.get("pct_change_1d"),
        "trend_score": benchmark_analysis.get("trend_score"),
        "trend_max": benchmark_analysis.get("trend_max"),
        "regime": regime,
        "max_exposure_pct": max_exp,
        "posture": posture,
        "guidance": guidance,
    }


def evaluate_trade_gate(
    stock_analysis: dict[str, Any],
    *,
    entry: float,
    stop: float,
    target: float | None,
    capital_million_vnd: float,
    risk_pct: float = 1.0,
    max_position_pct: float = 20.0,
    market_posture: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run pre-trade risk gatekeeper checks and compute 100-share VN lot sizing."""
    if entry <= 0 or stop <= 0 or entry <= stop:
        return {
            "verdict": "REJECTED",
            "reasons": ["Giá cắt lỗ phải dương và nhỏ hơn giá mua (entry)."],
            "lot_shares": 0,
            "position_value_m": 0.0,
            "position_pct": 0.0,
            "actual_risk_m": 0.0,
            "actual_risk_pct": 0.0,
            "rr_ratio": None,
        }
    if capital_million_vnd <= 0 or risk_pct <= 0 or max_position_pct <= 0:
        return {
            "verdict": "REJECTED",
            "reasons": ["Vốn, % rủi ro và % tỷ trọng tối đa phải lớn hơn 0."],
            "lot_shares": 0,
            "position_value_m": 0.0,
            "position_pct": 0.0,
            "actual_risk_m": 0.0,
            "actual_risk_pct": 0.0,
            "rr_ratio": None,
        }

    reasons: list[str] = []
    warnings: list[str] = []

    risk_per_share = entry - stop
    rr_ratio: float | None = None
    if target is not None and target > entry:
        rr_ratio = round((target - entry) / risk_per_share, 2)
        if rr_ratio < 2.0:
            reasons.append(f"Tỷ lệ Reward/Risk = {rr_ratio:.2f} < 2.0 (kỳ vọng lợi nhuận chưa đủ bù rủi ro).")
    elif target is not None and target <= entry:
        reasons.append("Giá mục tiêu (target) phải lớn hơn giá mua (entry).")

    if risk_pct > 2.0:
        reasons.append(f"Rủi ro mỗi lệnh {risk_pct:.2f}% > ngưỡng an toàn 2.0% NAV.")

    rsi14 = stock_analysis.get("rsi14")
    if rsi14 is not None and rsi14 > 75:
        warnings.append(f"RSI(14) = {rsi14} (> 75, vùng quá mua — dễ gặp nhịp điều chỉnh ngắn hạn).")

    regime = stock_analysis.get("regime")
    if regime == "DOWNTREND":
        warnings.append("Cổ phiếu đang ở trạng thái DOWNTREND (dưới SMA200) — xác suất breakout thành công thấp.")

    if market_posture and market_posture.get("regime") == "DOWNTREND":
        warnings.append("Thị trường chung (benchmark) đang DOWNTREND — chỉ nên thăm dò tỷ trọng nhỏ hoặc đứng ngoài.")

    # Sizing in thousand VND (capital_million_vnd * 1000)
    cap_thousand = capital_million_vnd * 1000.0
    risk_budget_thousand = cap_thousand * (risk_pct / 100.0)
    raw_shares = int(risk_budget_thousand // risk_per_share)

    max_pos_thousand = cap_thousand * (max_position_pct / 100.0)
    max_shares_by_cap = int(max_pos_thousand // entry)
    capped_shares = min(raw_shares, max_shares_by_cap)
    lot_shares = (capped_shares // 100) * 100

    if lot_shares == 0:
        reasons.append("Khối lượng tính được < 100 cổ phiếu (không đủ 1 lô sàn VN với ngân sách rủi ro hiện tại).")

    if raw_shares > max_shares_by_cap and lot_shares > 0:
        warnings.append(f"Đã giới hạn khối lượng theo trần tỷ trọng {max_position_pct:.0f}% NAV/mã.")

    pos_value_m = round((lot_shares * entry) / 1000.0, 2)
    pos_pct = round((pos_value_m / capital_million_vnd) * 100.0, 2)
    actual_risk_m = round((lot_shares * risk_per_share) / 1000.0, 2)
    actual_risk_pct = round((actual_risk_m / capital_million_vnd) * 100.0, 2)

    if reasons:
        verdict = "REJECTED"
    elif warnings:
        verdict = "CAUTION"
    else:
        verdict = "APPROVED"

    return {
        "verdict": verdict,
        "reasons": reasons + warnings,
        "lot_shares": lot_shares,
        "lots": lot_shares // 100,
        "position_value_m": pos_value_m,
        "position_pct": pos_pct,
        "actual_risk_m": actual_risk_m,
        "actual_risk_pct": actual_risk_pct,
        "rr_ratio": rr_ratio,
    }


def analyze_bars(
    ticker: str,
    bars: Sequence[dict[str, Any]],
    *,
    benchmark_bars: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute summary technical metrics and trend status for a single ticker."""
    if not bars:
        raise ValueError(f"Cannot analyze empty bars for {ticker}")

    closes = [float(b["close"]) for b in bars]
    highs = [float(b["high"]) for b in bars]
    lows = [float(b["low"]) for b in bars]
    volumes = [float(b["volume"]) for b in bars]

    latest = bars[-1]
    close = closes[-1]

    sma20 = sma(closes, 20)
    sma50 = sma(closes, 50)
    sma150 = sma(closes, 150)
    sma200 = sma(closes, 200)
    sma200_prev20 = sma(closes[:-20], 200) if len(closes) >= 220 else None

    rsi14 = rsi(closes, 14)
    atr14 = atr(bars, 14)
    atr_pct = (atr14 / close * 100.0) if (atr14 is not None and close > 0) else None

    vol_sma20 = sma(volumes, 20)
    vol_ratio = (volumes[-1] / vol_sma20) if (vol_sma20 is not None and vol_sma20 > 0) else None

    window_252_highs = highs[-252:]
    window_252_lows = lows[-252:]
    high_52w = max(window_252_highs)
    low_52w = min(window_252_lows)
    pct_from_52w_high = ((close / high_52w) - 1.0) * 100.0 if high_52w > 0 else None
    pct_from_52w_low = ((close / low_52w) - 1.0) * 100.0 if low_52w > 0 else None

    ret_1m = pct_return(closes, 21)
    ret_3m = pct_return(closes, 63)
    ret_6m = pct_return(closes, 126)

    rs_3m_vs_bench = None
    if benchmark_bars:
        bench_closes = [float(b["close"]) for b in benchmark_bars]
        bench_ret_3m = pct_return(bench_closes, 63)
        if ret_3m is not None and bench_ret_3m is not None:
            rs_3m_vs_bench = round(ret_3m - bench_ret_3m, 2)

    trend_checks = {
        "above_sma50": sma50 is not None and close > sma50,
        "above_sma150": sma150 is not None and close > sma150,
        "above_sma200": sma200 is not None and close > sma200,
        "sma50_above_sma150": sma50 is not None and sma150 is not None and sma50 > sma150,
        "sma150_above_sma200": sma150 is not None and sma200 is not None and sma150 > sma200,
        "sma200_rising": sma200 is not None and sma200_prev20 is not None and sma200 > sma200_prev20,
        "within_25pct_of_52w_high": pct_from_52w_high is not None and pct_from_52w_high >= -25.0,
        "above_30pct_from_52w_low": pct_from_52w_low is not None and pct_from_52w_low >= 30.0,
    }
    trend_score = sum(1 for passed in trend_checks.values() if passed)

    if trend_score >= 7:
        regime = "STRONG_UPTREND"
    elif sma50 is not None and sma200 is not None and close > sma50 > sma200:
        regime = "UPTREND"
    elif sma50 is not None and close > sma50:
        regime = "RECOVERY"
    elif sma200 is not None and close < sma200:
        regime = "DOWNTREND"
    else:
        regime = "CONSOLIDATION"

    def _r(val: float | None, digits: int = 2) -> float | None:
        return round(val, digits) if val is not None else None

    vcp = compute_vcp_metrics(bars)

    return {
        "ticker": ticker.upper(),
        "floor": latest.get("floor", ""),
        "latest_date": latest["date"],
        "bars_count": len(bars),
        "close": _r(close),
        "pct_change_1d": _r(latest.get("pct_change")),
        "volume": int(latest["volume"]),
        "volume_sma20": _r(vol_sma20, 0),
        "volume_ratio": _r(vol_ratio),
        "sma20": _r(sma20),
        "sma50": _r(sma50),
        "sma150": _r(sma150),
        "sma200": _r(sma200),
        "rsi14": _r(rsi14),
        "atr14": _r(atr14),
        "atr_pct": _r(atr_pct),
        "high_52w": _r(high_52w),
        "low_52w": _r(low_52w),
        "pct_from_52w_high": _r(pct_from_52w_high),
        "pct_from_52w_low": _r(pct_from_52w_low),
        "return_1m_pct": _r(ret_1m),
        "return_3m_pct": _r(ret_3m),
        "return_6m_pct": _r(ret_6m),
        "rs_3m_vs_benchmark_pct": rs_3m_vs_bench,
        "trend_score": trend_score,
        "trend_max": len(trend_checks),
        "trend_checks": trend_checks,
        "regime": regime,
        **vcp,
    }
