"""CLI for fetching and analyzing Vietnamese stocks via VNDIRECT public APIs."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from technical_indicators import analyze_bars
from vndirect_client import VNDirectClient, VNDirectError


def export_ohlcv_csv(bars: list[dict[str, Any]], path: str) -> None:
    """Write standardized ascending OHLCV CSV compatible with downstream skills."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["date", "open", "high", "low", "close", "volume"])
        for bar in bars:
            writer.writerow(
                [
                    bar["date"],
                    bar["open"],
                    bar["high"],
                    bar["low"],
                    bar["close"],
                    bar["volume"],
                ]
            )


def render_markdown(report: dict[str, Any]) -> str:
    """Render analysis results as a concise Markdown report."""
    lines = [
        "# Vietnam Stock Analyzer Report",
        f"**Generated:** {report['generated_at']}",
        f"**Source:** {report['source']}",
        f"**Price Unit (stocks):** {report['price_unit']}",
        f"**Benchmark:** {report['benchmark'] or 'None'}",
        "",
        "## Summary",
        "| Ticker | Floor | Date | Close | 1D % | RSI(14) | ATR% | Vol Ratio | 3M % | RS vs Bench | Trend | Regime |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | --- |",
    ]

    for item in report["results"]:
        lines.append(
            "| {ticker} | {floor} | {latest_date} | {close} | {d1} | {rsi14} | {atr_pct} | {vol_ratio} | {r3m} | {rs} | {trend} | {regime} |".format(
                ticker=item["ticker"],
                floor=item["floor"] or "-",
                latest_date=item["latest_date"],
                close=item["close"],
                d1=f"{item['pct_change_1d']}%" if item["pct_change_1d"] is not None else "-",
                rsi14=item["rsi14"] if item["rsi14"] is not None else "-",
                atr_pct=f"{item['atr_pct']}%" if item["atr_pct"] is not None else "-",
                vol_ratio=f"{item['volume_ratio']}x" if item["volume_ratio"] is not None else "-",
                r3m=f"{item['return_3m_pct']}%" if item["return_3m_pct"] is not None else "-",
                rs=(
                    f"{item['rs_3m_vs_benchmark_pct']:+.2f}%"
                    if item["rs_3m_vs_benchmark_pct"] is not None
                    else "-"
                ),
                trend=f"{item['trend_score']}/{item['trend_max']}",
                regime=item["regime"],
            )
        )

    if report["errors"]:
        lines.extend(["", "## Errors"])
        for err in report["errors"]:
            lines.append(f"- **{err['ticker']}**: {err['error']}")

    if report["exported_csvs"]:
        lines.extend(["", "## Exported CSV Files"])
        for csv_path in report["exported_csvs"]:
            lines.append(f"- `{csv_path}`")

    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch and analyze Vietnamese stocks (HOSE/HNX/UPCOM) via VNDIRECT public API."
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        required=True,
        help="Vietnamese stock or index tickers (e.g. FPT VCB HPG VNINDEX)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=400,
        help="Calendar lookback days to fetch (default: 400)",
    )
    parser.add_argument(
        "--benchmark",
        default="VNINDEX",
        help="Benchmark index code for relative strength (default: VNINDEX)",
    )
    parser.add_argument(
        "--no-benchmark",
        action="store_true",
        help="Disable benchmark comparison",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Use unadjusted OHLC prices instead of split/dividend-adjusted prices",
    )
    parser.add_argument(
        "--vnd",
        action="store_true",
        help="Scale stock prices by 1000 to output full VND instead of thousand-VND",
    )
    parser.add_argument(
        "--export-csv",
        action="store_true",
        help="Export standardized OHLCV CSV files to --output-dir",
    )
    parser.add_argument(
        "--output-dir",
        default="reports",
        help="Directory for JSON, Markdown, and CSV outputs (default: reports)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    client = VNDirectClient()
    multiplier = 1000.0 if args.vnd else 1.0
    adjusted = not args.raw
    benchmark_code = None if args.no_benchmark else args.benchmark.strip().upper()

    benchmark_bars = None
    errors: list[dict[str, str]] = []
    if benchmark_code:
        try:
            benchmark_bars = client.fetch_ohlcv(benchmark_code, days=args.days)
        except VNDirectError as exc:
            errors.append({"ticker": benchmark_code, "error": str(exc)})
            benchmark_code = None

    results: list[dict[str, Any]] = []
    exported_csvs: list[str] = []
    date_tag = datetime.now().strftime("%Y-%m-%d")

    for raw_ticker in args.tickers:
        ticker = raw_ticker.strip().upper()
        if not ticker:
            continue
        try:
            bars = client.fetch_ohlcv(
                ticker,
                days=args.days,
                adjusted=adjusted,
                price_multiplier=multiplier,
            )
            analysis = analyze_bars(ticker, bars, benchmark_bars=benchmark_bars)
            results.append(analysis)
            if args.export_csv:
                csv_path = os.path.join(args.output_dir, f"{ticker}_ohlcv_{date_tag}.csv")
                export_ohlcv_csv(bars, csv_path)
                exported_csvs.append(csv_path)
        except VNDirectError as exc:
            errors.append({"ticker": ticker, "error": str(exc)})

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ts_tag = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    report = {
        "schema_version": "1.0",
        "generated_at": now_str,
        "source": "VNDIRECT finfo-api v4",
        "price_unit": "VND" if args.vnd else "thousand_VND",
        "adjusted": adjusted,
        "benchmark": benchmark_code,
        "results": results,
        "exported_csvs": exported_csvs,
        "errors": errors,
    }

    os.makedirs(args.output_dir, exist_ok=True)
    json_path = os.path.join(args.output_dir, f"vn_stock_analyzer_{ts_tag}.json")
    md_path = os.path.join(args.output_dir, f"vn_stock_analyzer_{ts_tag}.md")

    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(render_markdown(report))

    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")
    for csv_path in exported_csvs:
        print(f"CSV exported: {csv_path}")
    for item in results:
        print(
            f"{item['ticker']} ({item['latest_date']}): close={item['close']}, "
            f"RSI14={item['rsi14']}, Trend={item['trend_score']}/{item['trend_max']} ({item['regime']})"
        )
    if errors:
        for err in errors:
            print(f"ERROR {err['ticker']}: {err['error']}", file=sys.stderr)

    return 0 if results else 1


if __name__ == "__main__":
    raise SystemExit(main())
