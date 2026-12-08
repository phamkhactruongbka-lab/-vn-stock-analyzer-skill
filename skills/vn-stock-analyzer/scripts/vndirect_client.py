"""Public VNDIRECT finfo-api client for Vietnamese stocks and indices."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any

import requests

STOCK_PRICES_URL = "https://api-finfo.vndirect.com.vn/v4/stock_prices"
MARKET_PRICES_URL = "https://api-finfo.vndirect.com.vn/v4/vnmarket_prices"

INDEX_CODES = frozenset({"VNINDEX", "VN30", "HNX", "HNX30", "UPCOM"})

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; claude-trading-skills/1.0)",
    "Accept": "application/json",
}


class VNDirectError(RuntimeError):
    """Raised when VNDIRECT API request or response validation fails."""


def _finite_positive(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    val = float(value)
    if not math.isfinite(val) or val <= 0:
        return None
    return val


def _finite_non_negative(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    val = float(value)
    if not math.isfinite(val) or val < 0:
        return 0.0
    return val


def normalize_bar(
    raw: dict[str, Any],
    *,
    is_index: bool = False,
    adjusted: bool = True,
    price_multiplier: float = 1.0,
) -> dict[str, Any] | None:
    """Normalize a single VNDIRECT bar into standard OHLCV dict.

    Returns ``None`` if required date or close price is missing/invalid.
    """
    bar_date = raw.get("date")
    if not isinstance(bar_date, str) or len(bar_date) != 10:
        return None

    if not is_index and adjusted:
        open_p = _finite_positive(raw.get("adOpen")) or _finite_positive(raw.get("open"))
        high_p = _finite_positive(raw.get("adHigh")) or _finite_positive(raw.get("high"))
        low_p = _finite_positive(raw.get("adLow")) or _finite_positive(raw.get("low"))
        close_p = _finite_positive(raw.get("adClose")) or _finite_positive(raw.get("close"))
    else:
        open_p = _finite_positive(raw.get("open"))
        high_p = _finite_positive(raw.get("high"))
        low_p = _finite_positive(raw.get("low"))
        close_p = _finite_positive(raw.get("close"))

    if close_p is None:
        return None

    open_p = (open_p if open_p is not None else close_p) * price_multiplier
    high_p = (high_p if high_p is not None else close_p) * price_multiplier
    low_p = (low_p if low_p is not None else close_p) * price_multiplier
    close_p = close_p * price_multiplier

    if is_index:
        volume = _finite_non_negative(raw.get("accumulatedVol"))
    else:
        volume = _finite_non_negative(raw.get("nmVolume"))

    return {
        "date": bar_date,
        "open": round(open_p, 4),
        "high": round(high_p, 4),
        "low": round(low_p, 4),
        "close": round(close_p, 4),
        "volume": int(round(volume)),
        "floor": raw.get("floor") or "",
        "pct_change": raw.get("pctChange"),
    }


class VNDirectClient:
    """HTTP client for VNDIRECT public finfo-api v4 endpoints."""

    def __init__(
        self,
        session: requests.Session | None = None,
        timeout: int = 15,
    ) -> None:
        self.session = session or requests.Session()
        self.timeout = timeout

    def fetch_ohlcv(
        self,
        ticker: str,
        *,
        days: int = 400,
        adjusted: bool = True,
        price_multiplier: float = 1.0,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch chronological (oldest-first) daily OHLCV bars for a VN ticker or index."""
        code = ticker.strip().upper()
        if not code:
            raise VNDirectError("Ticker cannot be empty")

        is_index = code in INDEX_CODES
        url = MARKET_PRICES_URL if is_index else STOCK_PRICES_URL
        ref_end = end_date or date.today()
        start_date = ref_end - timedelta(days=days)
        multiplier = 1.0 if is_index else price_multiplier

        params = {
            "sort": "date",
            "q": f"code:{code}~date:gte:{start_date.isoformat()}",
            "size": max(days, 500),
        }

        try:
            resp = self.session.get(url, params=params, headers=DEFAULT_HEADERS, timeout=self.timeout)
        except requests.RequestException as exc:
            raise VNDirectError(f"Network error fetching {code}: {exc}") from exc

        if resp.status_code != 200:
            raise VNDirectError(f"VNDIRECT API returned HTTP {resp.status_code} for {code}")

        try:
            payload = resp.json()
        except ValueError as exc:
            raise VNDirectError(f"Invalid JSON from VNDIRECT for {code}: {exc}") from exc

        rows = payload.get("data")
        if not isinstance(rows, list):
            raise VNDirectError(f"Unexpected payload format for {code}")

        by_date: dict[str, dict[str, Any]] = {}
        for row in rows:
            if not isinstance(row, dict):
                continue
            bar = normalize_bar(
                row,
                is_index=is_index,
                adjusted=adjusted,
                price_multiplier=multiplier,
            )
            if bar is not None:
                by_date[bar["date"]] = bar

        bars = [by_date[d] for d in sorted(by_date)]
        if not bars:
            raise VNDirectError(f"No valid OHLCV bars found for {code}")
        return bars
