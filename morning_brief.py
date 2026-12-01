"""Build one morning email with overnight headlines and today's schedule."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
from math import isfinite

import requests

from morning_calendar import render_today
from overnight_digest import ROOT, collect, render, window


RATES_MARKETS = {
    "GB": "UK",
    "DE": "Germany",
    "JP": "Japan",
    "CN": "China",
    "US": "US",
}
RATES_URL = "https://scanner.tradingview.com/global/scan"
LOG = logging.getLogger(__name__)


def render_rates():
    symbols = [f"TVC:{country}{tenor}" for country in RATES_MARKETS for tenor in ("02Y", "10Y")]
    quotes = {}
    try:
        response = requests.post(
            RATES_URL,
            json={
                "symbols": {"tickers": symbols, "query": {"types": []}},
                "columns": ["close", "time"],
                "range": [0, len(symbols)],
            },
            timeout=(4, 8),
        )
        response.raise_for_status()
        for row in response.json()["data"]:
            try:
                symbol = row["s"]
                value, timestamp = row["d"]
                if symbol in symbols and isfinite(value):
                    quotes[symbol] = (value, datetime.fromtimestamp(timestamp, timezone.utc).date())
            except (KeyError, TypeError, ValueError, OverflowError, OSError):
                continue
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        LOG.warning("Sovereign rates unavailable (%s)", type(exc).__name__)

    lines = [
        "## Sovereign rates",
        "Latest available government bond yields (feed dates in UTC). 2s10s is 10Y minus 2Y in basis points.",
    ]
    for country, name in RATES_MARKETS.items():
        two_year = quotes.get(f"TVC:{country}02Y")
        ten_year = quotes.get(f"TVC:{country}10Y")
        spread = "—"
        if two_year and ten_year and two_year[1] == ten_year[1]:
            spread = f"{(ten_year[0] - two_year[0]) * 100:+.1f} bp"
        two_text = f"{two_year[0]:.3f}% ({two_year[1]:%b %d})" if two_year else "—"
        ten_text = f"{ten_year[0]:.3f}% ({ten_year[1]:%b %d})" if ten_year else "—"
        lines.append(f"**{name}** · 2Y {two_text} · 10Y {ten_text} · 2s10s {spread}")
    lines.append("[Source: TradingView government bonds](https://www.tradingview.com/markets/bonds/)")
    return "\n".join(lines)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    start, end = window()
    with ThreadPoolExecutor(max_workers=3) as pool:
        calendar = pool.submit(render_today, end.date())
        rates = pool.submit(render_rates)
        failed_feeds = set()
        stories = collect(start, end, failed_feeds)
    headlines = render(start, end, stories, failed_feeds)
    # Put timed releases first so they are visible in the email preview.
    title, _, digest_body = headlines.partition("\n")
    report = f"{title}\n\n{calendar.result()}\n{rates.result()}\n\n## Overnight headlines\n{digest_body}"
    (ROOT / "morning_brief.md").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
